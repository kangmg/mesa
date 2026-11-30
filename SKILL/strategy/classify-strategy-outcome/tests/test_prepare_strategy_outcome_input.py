import importlib.util
import json
import tempfile
import unittest
import io
from contextlib import redirect_stdout
from unittest.mock import patch
from pathlib import Path


SCRIPT = (
    Path(__file__).parents[1]
    / "scripts"
    / "prepare_strategy_outcome_input.py"
)
SPEC = importlib.util.spec_from_file_location("prepare_strategy_outcome_input", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class PrepareStrategyOutcomeInputTests(unittest.TestCase):
    def test_assembles_only_bounded_inputs_and_uses_latest_diagnosis(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            strategy = root / "generated_strategies.py"
            strategy.write_text(
                "generated_strategies = "
                + repr(
                    {
                        "target_task": {
                            "author_reported_claim": {"statement": "Claim"}
                        },
                        "strategies": [
                            {
                                "strategy_id": "S1",
                                "title": "First",
                                "hypothesis": {"statement": "Hypothesis 1"},
                                "results": {
                                    "expected_computational_results": [
                                        {"statement": "Expected 1", "ignored": True}
                                    ],
                                    "computational_benchmark_comparisons": [
                                        {"statement": "Benchmark 1", "ignored": True}
                                    ],
                                },
                                "ignored": True,
                            },
                            {
                                "strategy_id": "S2",
                                "title": "Second",
                                "hypothesis": {"statement": "Hypothesis 2"},
                                "results": {
                                    "expected_computational_results": [
                                        {"statement": "Expected 2"}
                                    ],
                                    "computational_benchmark_comparisons": [
                                        {"statement": "Benchmark 2"}
                                    ],
                                },
                            },
                        ],
                        "prioritization": {
                            "recommended_order": ["S1", "S2"],
                            "rationale": [{"statement": "Order rationale", "ignored": True}],
                            "ignored": True,
                        },
                        "ignored": True,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            recipe_root = root / "S1_explicit_recipe"
            recipe_root.mkdir()
            (recipe_root / "recipe_index.json").write_text(
                json.dumps(
                    {
                        "strategy_id": "S1",
                        "procedures": [{"procedure_id": "P001"}],
                    }
                ),
                encoding="utf-8",
            )
            evidence = root / "analysis" / "evaluation.json"
            evidence.parent.mkdir()
            evidence.write_text('{"score": 1}', encoding="utf-8")
            missing = root / "analysis" / "missing_evidence.json"
            missing.write_text(
                '{"status":"unresolved","requirements":[{"missing_artifacts":["density"]}]}',
                encoding="utf-8",
            )
            procedure_dir = recipe_root / "P001"
            procedure_dir.mkdir()
            for suffix, verdict in (("", "fail"), ("-R1", "pass")):
                (procedure_dir / f"procedure_diagnosis{suffix}.json").write_text(
                    json.dumps(
                        {
                            "procedure_id": "P001",
                            "verdict": verdict,
                            "coverage": {"expected": ["C001"]},
                            "outputs_for_strategy_diagnosis": [
                                "analysis/evaluation.json",
                                "analysis/missing_evidence.json",
                            ],
                            "execution_gaps": [],
                            "ignored": True,
                        }
                    ),
                    encoding="utf-8",
                )
            self.write_decision(
                procedure_dir / "repair_decision.json",
                "P001",
                "S1_explicit_recipe/P001/procedure_diagnosis.json",
                "repair_once",
            )
            self.write_outcome(
                procedure_dir / "repair_outcome-R1.json", "P001", "resolved"
            )

            args = MODULE.argparse.Namespace(
                project_root=root,
                strategy_artifact=Path("generated_strategies.py"),
                strategy_id="S1",
                recipe_root=Path("S1_explicit_recipe"),
                missing_evidence=[],
                output=Path("out.json"),
            )
            result = MODULE.assemble(args)

            self.assertEqual(result["procedure_diagnoses"][0]["verdict"], "pass")
            self.assertTrue(
                result["procedure_diagnoses"][0]["source"].endswith(
                    "P001/procedure_diagnosis-R1.json"
                )
            )
            self.assertEqual(result["scientific_outputs"][0]["data"], {"score": 1})
            self.assertEqual(
                result["missing_evidence"][0]["data"]["status"], "unresolved"
            )
            self.assertNotIn("ignored", result["strategy_context"])
            self.assertEqual(
                result["strategy_context"]["strategies"][0]["results"][
                    "expected_computational_results"
                ],
                [{"statement": "Expected 1"}],
            )
            args.scientific_output = [Path(result["scientific_outputs"][0]["source"])]
            terminal = root / result["procedure_diagnoses"][0]["source"]
            diagnosis = json.loads(terminal.read_text())
            (root / "raw.traj").write_bytes(b"raw numerical evidence")
            diagnosis["outputs_for_strategy_diagnosis"].append("raw.traj")
            terminal.write_text(json.dumps(diagnosis))
            selected = MODULE.assemble(args)
            self.assertEqual(selected["scientific_outputs"], result["scientific_outputs"])
            self.assertEqual(selected["missing_evidence"], result["missing_evidence"])
            self.assertIn("raw.traj", selected["procedure_diagnoses"][0]["outputs_for_strategy_diagnosis"])
            args.scientific_output = [Path("unlisted.json")]
            with self.assertRaisesRegex(MODULE.AssemblyError, "not listed"):
                MODULE.assemble(args)

    def test_stdout_assembly_creates_no_handoff_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            args = MODULE.argparse.Namespace(output=None, project_root=Path(temporary))
            stdout = io.StringIO()
            with patch.object(MODULE, "parse_args", return_value=args), \
                 patch.object(MODULE, "assemble", return_value={"value": 1}), redirect_stdout(stdout):
                self.assertEqual(MODULE.main(), 0)
            self.assertEqual(json.loads(stdout.getvalue()), {"value": 1})
            self.assertEqual(list(Path(temporary).iterdir()), [])

    def test_rejects_unreferenced_non_json_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "result.csv").write_text("value\n1\n", encoding="utf-8")
            with self.assertRaisesRegex(MODULE.AssemblyError, "not JSON"):
                MODULE.load_bounded_json(
                    Path("result.csv"), root.resolve(), "Strategy-diagnosis output"
                )

    def test_rejects_repair_after_no_repair(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe_root, procedure_dir, recipe_index = self.procedure_fixture(root)
            self.write_diagnosis(procedure_dir / "procedure_diagnosis.json")
            self.write_decision(
                procedure_dir / "repair_decision.json",
                "P001",
                "S1_explicit_recipe/P001/procedure_diagnosis.json",
                "no_repair",
            )
            self.write_diagnosis(procedure_dir / "procedure_diagnosis-R1.json")
            self.write_outcome(
                procedure_dir / "repair_outcome-R1.json", "P001", "resolved"
            )

            with self.assertRaisesRegex(MODULE.AssemblyError, "not authorized"):
                MODULE.terminal_diagnoses(recipe_root, recipe_index, root.resolve())

    def test_rejects_repair_without_outcome(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe_root, procedure_dir, recipe_index = self.procedure_fixture(root)
            self.write_diagnosis(procedure_dir / "procedure_diagnosis.json")
            self.write_decision(
                procedure_dir / "repair_decision.json",
                "P001",
                "S1_explicit_recipe/P001/procedure_diagnosis.json",
                "repair_once",
            )
            self.write_diagnosis(procedure_dir / "procedure_diagnosis-R1.json")

            with self.assertRaisesRegex(MODULE.AssemblyError, "repair_outcome-R1"):
                MODULE.terminal_diagnoses(recipe_root, recipe_index, root.resolve())

    def test_accepts_authorized_two_repair_chain(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe_root, procedure_dir, recipe_index = self.procedure_fixture(root)
            self.write_diagnosis(procedure_dir / "procedure_diagnosis.json")
            self.write_decision(
                procedure_dir / "repair_decision.json",
                "P001",
                "S1_explicit_recipe/P001/procedure_diagnosis.json",
                "repair_once",
            )
            self.write_diagnosis(procedure_dir / "procedure_diagnosis-R1.json")
            self.write_outcome(
                procedure_dir / "repair_outcome-R1.json", "P001", "unresolved"
            )
            self.write_decision(
                procedure_dir / "repair_decision-R1.json",
                "P001",
                "S1_explicit_recipe/P001/procedure_diagnosis-R1.json",
                "repair_once",
            )
            self.write_diagnosis(
                procedure_dir / "procedure_diagnosis-R2.json", verdict="pass"
            )
            self.write_outcome(
                procedure_dir / "repair_outcome-R2.json", "P001", "resolved"
            )

            diagnoses = MODULE.terminal_diagnoses(
                recipe_root, recipe_index, root.resolve()
            )

            self.assertEqual(
                diagnoses[0][1], procedure_dir / "procedure_diagnosis-R2.json"
            )

    def test_accepts_explicit_json_only_provenance_supersession(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe_root, procedure_dir, recipe_index = self.procedure_fixture(root)
            source = {
                "procedure_id": "P001",
                "verdict": "pass",
                "coverage": {"expected": ["C001"], "completed": ["C001"]},
                "outputs_for_strategy_diagnosis": [
                    "analysis/summary.json",
                    "structures/POSCAR",
                    "analysis/metrics.csv",
                ],
                "execution_gaps": [],
            }
            (procedure_dir / "procedure_diagnosis.json").write_text(
                json.dumps(source), encoding="utf-8"
            )
            self.write_decision(
                procedure_dir / "repair_decision.json",
                "P001",
                "S1_explicit_recipe/P001/procedure_diagnosis.json",
                "no_repair",
            )
            superseding = dict(source)
            superseding["outputs_for_strategy_diagnosis"] = [
                "analysis/summary.json"
            ]
            (procedure_dir / "procedure_diagnosis-provenance.json").write_text(
                json.dumps(superseding), encoding="utf-8"
            )
            self.write_provenance_supersession(procedure_dir)

            diagnoses = MODULE.terminal_diagnoses(
                recipe_root, recipe_index, root.resolve()
            )

            self.assertEqual(
                diagnoses[0][1],
                procedure_dir / "procedure_diagnosis-provenance.json",
            )

    def test_rejects_provenance_supersession_that_changes_verdict(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe_root, procedure_dir, recipe_index = self.procedure_fixture(root)
            source = {
                "procedure_id": "P001",
                "verdict": "warn",
                "coverage": {},
                "outputs_for_strategy_diagnosis": [
                    "analysis/summary.json",
                    "structures/POSCAR",
                ],
                "execution_gaps": [],
            }
            (procedure_dir / "procedure_diagnosis.json").write_text(
                json.dumps(source), encoding="utf-8"
            )
            superseding = dict(source)
            superseding["verdict"] = "pass"
            superseding["outputs_for_strategy_diagnosis"] = [
                "analysis/summary.json"
            ]
            (procedure_dir / "procedure_diagnosis-provenance.json").write_text(
                json.dumps(superseding), encoding="utf-8"
            )
            self.write_provenance_supersession(procedure_dir)

            with self.assertRaisesRegex(
                MODULE.AssemblyError, "changed diagnosis content"
            ):
                MODULE.terminal_diagnoses(
                    recipe_root, recipe_index, root.resolve()
                )

    @staticmethod
    def procedure_fixture(root):
        recipe_root = root / "S1_explicit_recipe"
        procedure_dir = recipe_root / "P001"
        procedure_dir.mkdir(parents=True)
        recipe_index = {"procedures": [{"procedure_id": "P001"}]}
        return recipe_root, procedure_dir, recipe_index

    @staticmethod
    def write_diagnosis(path, verdict="warn"):
        path.write_text(
            json.dumps(
                {
                    "procedure_id": "P001",
                    "verdict": verdict,
                    "coverage": {},
                    "outputs_for_strategy_diagnosis": [],
                    "execution_gaps": [],
                }
            ),
            encoding="utf-8",
        )

    @staticmethod
    def write_decision(path, procedure_id, source_diagnosis, decision):
        path.write_text(
            json.dumps(
                {
                    "procedure_id": procedure_id,
                    "source_diagnosis": source_diagnosis,
                    "decision": decision,
                }
            ),
            encoding="utf-8",
        )

    @staticmethod
    def write_outcome(path, procedure_id, status):
        path.write_text(
            json.dumps({"procedure_id": procedure_id, "status": status}),
            encoding="utf-8",
        )

    @staticmethod
    def write_provenance_supersession(procedure_dir):
        procedure_dir.joinpath("provenance_supersession.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "procedure_id": "P001",
                    "source_diagnosis": (
                        "S1_explicit_recipe/P001/procedure_diagnosis.json"
                    ),
                    "superseding_diagnosis": (
                        "S1_explicit_recipe/P001/"
                        "procedure_diagnosis-provenance.json"
                    ),
                    "authorization": {
                        "type": "explicit_user_authorization",
                        "scope": (
                            "remove_redundant_non_json_"
                            "strategy_diagnosis_outputs"
                        ),
                    },
                    "reason": "Remove redundant non-JSON handoff paths.",
                }
            ),
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()
