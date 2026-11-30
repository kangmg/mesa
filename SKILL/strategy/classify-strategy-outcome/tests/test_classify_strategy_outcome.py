import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


SCRIPT = (
    Path(__file__).parents[1] / "scripts" / "classify_strategy_outcome.py"
)
SPEC = importlib.util.spec_from_file_location("classify_strategy_outcome", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def assembled_input():
    return {
        "schema_version": "1.0",
        "current_strategy_id": "S1",
        "sources": {
            "strategy_artifact": "strategy/generated_strategies.py",
            "recipe_index": "strategy_execution/S1/recipe_index.json",
        },
        "strategy_context": {
            "target_task": {
                "author_reported_claim": {"statement": "Target claim"}
            },
            "strategies": [
                {
                    "strategy_id": "S1",
                    "title": "Current",
                    "hypothesis": {"statement": "Current hypothesis"},
                    "results": {
                        "expected_computational_results": [],
                        "computational_benchmark_comparisons": [],
                    },
                },
                {
                    "strategy_id": "S2",
                    "title": "Next",
                    "hypothesis": {"statement": "Next hypothesis"},
                    "results": {
                        "expected_computational_results": [],
                        "computational_benchmark_comparisons": [],
                    },
                },
            ],
            "prioritization": {
                "recommended_order": ["S1", "S2"],
                "rationale": [{"statement": "S1 informs S2"}],
            },
        },
        "procedure_diagnoses": [
            {
                "source": "strategy_execution/S1/P001/diagnosis.json",
                "procedure_id": "P001",
                "verdict": "warn",
                "coverage": {},
                "outputs_for_strategy_diagnosis": ["analysis/evaluation.json"],
                "execution_gaps": [{"problem": "One output is incomplete"}],
            }
        ],
        "scientific_outputs": [
            {
                "source": "analysis/evaluation.json",
                "referenced_by": ["P001"],
                "data": {"result": "positive"},
            }
        ],
        "missing_evidence": [],
    }


def base_result(classification):
    return {
        "schema_version": "1.0",
        "strategy_id": "S1",
        "classification": classification,
        "reason": "Evidence-based reason.",
        "evidence_sources": ["strategy/generated_strategies.py"],
        "next_run": None,
        "blocker": None,
    }


class ClassifyStrategyOutcomeTests(unittest.TestCase):
    def test_shared_api_and_nested_response_parsing(self):
        response = {'output': [{'content': [{'type': 'output_text', 'text': '{"ok": true}'}]}]}
        payload = MODULE.build_payload(assembled_input(), 'test-model')
        with patch('mesa_io.urllib.request.urlopen', return_value=io.BytesIO(json.dumps(response).encode())) as send:
            result = MODULE.call_openai(payload, 'synthetic-test-key')
        self.assertEqual(MODULE.parse_output(result), {'ok': True})
        self.assertEqual(json.loads(send.call_args.args[0].data), payload)
        self.assertEqual(send.call_args.kwargs['timeout'], 600)

    def test_modern_finalization_separates_verdict_and_route(self):
        for verdict in ('supported', 'negative', 'unresolved'):
            result = base_result('finalize')
            result['schema_version'] = '1.1'
            result['evidence_sources'].append('analysis/evaluation.json')
            result['thermodynamic_assessment'] = {
                'verdict': verdict, 'target': 'OER energy diagram',
                'claim_relation': 'different',
                'strength': 'weak' if verdict == 'supported' else 'none',
                'limitations': ['Not evidence for reconstruction stability.']}
            self.assertEqual(MODULE.validate_classification(result, assembled_input()), result)
            result['thermodynamic_assessment']['strength'] = 'none' if verdict == 'supported' else 'strong'
            with self.assertRaises(MODULE.ClassificationError):
                MODULE.validate_classification(result, assembled_input())

    def test_modern_rejects_legacy_success_and_missing_assessment(self):
        result = base_result('manuscript_ready')
        result['schema_version'] = '1.1'
        result['evidence_sources'].append('analysis/evaluation.json')
        with self.assertRaises(MODULE.ClassificationError):
            MODULE.validate_classification(result, assembled_input())
        result['thermodynamic_assessment'] = {
            'verdict': 'supported', 'target': 'H adsorption', 'claim_relation': 'partial',
            'strength': 'weak', 'limitations': []}
        with self.assertRaises(MODULE.ClassificationError):
            MODULE.validate_classification(result, assembled_input())

    def test_finalization_cannot_drop_evidence_or_schedule_work(self):
        result = base_result('finalize')
        result['schema_version'] = '1.1'
        result['thermodynamic_assessment'] = {
            'verdict': 'negative', 'target': 'H adsorption', 'claim_relation': 'aligned',
            'strength': 'none', 'limitations': ['Sampled models only.']}
        with self.assertRaises(MODULE.ClassificationError):
            MODULE.validate_classification(result, assembled_input())
        result['evidence_sources'].append('analysis/evaluation.json')
        result['next_run'] = {'mode': 'replace_strategy'}
        with self.assertRaises(MODULE.ClassificationError):
            MODULE.validate_classification(result, assembled_input())

    def test_stdin_dry_run_needs_no_input_file_or_api(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "outcome.json"
            with patch.object(sys, "argv", [str(SCRIPT), "--input", "-", "--output", str(output), "--dry-run"]), \
                 patch.object(sys, "stdin", io.StringIO(json.dumps(assembled_input()))), \
                 patch.object(MODULE, "call_openai") as call, redirect_stdout(io.StringIO()):
                self.assertEqual(MODULE.main(), 0)
                call.assert_not_called()
            self.assertEqual(list(Path(temporary).iterdir()), [])

    def test_dry_run_validates_input_without_calling_api(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            input_path = root / "input.json"
            output_path = root / "output.json"
            input_path.write_text(json.dumps(assembled_input()), encoding="utf-8")
            argv = [
                str(SCRIPT),
                "--input",
                str(input_path),
                "--output",
                str(output_path),
                "--dry-run",
            ]
            with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()):
                self.assertEqual(MODULE.main(), 0)
            self.assertFalse(output_path.exists())

    def test_accepts_manuscript_ready_with_strategy_and_scientific_sources(self):
        result = base_result("manuscript_ready")
        result["evidence_sources"].append("analysis/evaluation.json")
        self.assertEqual(
            MODULE.validate_classification(result, assembled_input()),
            result,
        )

    def test_accepts_bounded_strategy_extension(self):
        result = base_result("extend_strategy")
        result["evidence_sources"].append("analysis/evaluation.json")
        result["next_run"] = {
            "mode": "extend_strategy",
            "target_strategy_id": "S1",
            "input_sources": ["analysis/evaluation.json"],
            "report": [
                "Evidence gap: A localized comparison remains absent.",
                "Additional procedure: Compute the missing bounded comparison.",
                "Expected evidence: Produce a directly comparable scientific result.",
            ],
        }
        self.assertEqual(
            MODULE.validate_classification(result, assembled_input()),
            result,
        )

    def test_accepts_bounded_current_strategy_repair(self):
        result = base_result("repair_current_strategy")
        result["evidence_sources"].append(
            "strategy_execution/S1/P001/diagnosis.json"
        )
        result["next_run"] = {
            "mode": "repair_current_strategy",
            "target_strategy_id": "S1",
            "input_sources": ["strategy_execution/S1/P001/diagnosis.json"],
            "report": [
                "Repair basis: A correctable execution defect makes a required result unreliable.",
                "Repair action: Rerun the affected work with a bounded corrected configuration.",
                "Expected evidence: Restore the required result for the intended strategy judgment.",
            ],
        }
        self.assertEqual(
            MODULE.validate_classification(result, assembled_input()),
            result,
        )

    def test_repair_must_target_current_strategy(self):
        result = base_result("repair_current_strategy")
        result["evidence_sources"].append(
            "strategy_execution/S1/P001/diagnosis.json"
        )
        result["next_run"] = {
            "mode": "repair_current_strategy",
            "target_strategy_id": "S2",
            "input_sources": ["strategy_execution/S1/P001/diagnosis.json"],
            "report": [
                "Repair basis: A correctable execution defect makes a required result unreliable.",
                "Repair action: Rerun the affected work with a bounded corrected configuration.",
                "Expected evidence: Restore the required result for the intended strategy judgment.",
            ],
        }
        with self.assertRaisesRegex(MODULE.ClassificationError, "current strategy"):
            MODULE.validate_classification(result, assembled_input())

    def test_prerequisite_requires_other_strategy_and_scientific_source(self):
        result = base_result("prerequisite")
        result["evidence_sources"].append("analysis/evaluation.json")
        result["next_run"] = {
            "mode": "prerequisite",
            "target_strategy_id": "S2",
            "input_sources": ["analysis/evaluation.json"],
            "report": [
                "Inherited value: Carry the computed descriptor into S2.",
                "Run objective: Test the S2 hypothesis using that descriptor.",
            ],
        }
        self.assertEqual(
            MODULE.validate_classification(result, assembled_input()),
            result,
        )

    def test_replace_strategy_includes_failure_and_replacement_run(self):
        result = base_result("replace_strategy")
        result["evidence_sources"].append("analysis/evaluation.json")
        result["next_run"] = {
            "mode": "replace_strategy",
            "target_strategy_id": None,
            "input_sources": ["analysis/evaluation.json"],
            "report": [
                "Failed expectation: The predicted activity advantage was absent.",
                "Observed evidence: The evaluated trend opposed the hypothesis.",
                "Replacement implication: Avoid the unsupported descriptor direction.",
                "Replacement hypothesis: A different mechanism controls activity.",
                "Procedure: Compute a bounded comparison for the alternative mechanism.",
                "Expected evidence: Produce a discriminating mechanism comparison.",
            ],
        }
        self.assertEqual(
            MODULE.validate_classification(result, assembled_input()),
            result,
        )

    def test_rejects_report_longer_than_six_items(self):
        result = base_result("replace_strategy")
        result["evidence_sources"].append("analysis/evaluation.json")
        result["next_run"] = {
            "mode": "replace_strategy",
            "target_strategy_id": None,
            "input_sources": ["analysis/evaluation.json"],
            "report": ["Sentence."] * 7,
        }
        with self.assertRaisesRegex(MODULE.ClassificationError, "six nonempty items"):
            MODULE.validate_classification(result, assembled_input())

    def test_accepts_compact_report_without_sentence_or_prefix_rules(self):
        result = base_result("extend_strategy")
        result["evidence_sources"].append("analysis/evaluation.json")
        result["next_run"] = {
            "mode": "extend_strategy",
            "target_strategy_id": "S1",
            "input_sources": ["analysis/evaluation.json"],
            "report": [
                "Missing comparison. Compute it with the same 0.01 eV criterion",
            ],
        }
        self.assertEqual(MODULE.validate_classification(result, assembled_input()), result)

    def test_rejects_invented_evidence_source(self):
        result = base_result("replace_strategy")
        result["evidence_sources"] = ["invented.json"]
        with self.assertRaisesRegex(MODULE.ClassificationError, "Invented"):
            MODULE.validate_classification(result, assembled_input())

    def test_blocked_requires_explicit_blocker(self):
        result = base_result("blocked")
        with self.assertRaisesRegex(MODULE.ClassificationError, "blocker"):
            MODULE.validate_classification(result, assembled_input())


if __name__ == "__main__":
    unittest.main()
