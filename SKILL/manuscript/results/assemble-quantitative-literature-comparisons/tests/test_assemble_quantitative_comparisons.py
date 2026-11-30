#!/usr/bin/env python3

import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "assemble_quantitative_comparisons.py"
)
SPEC = importlib.util.spec_from_file_location("comparison_engine", SCRIPT)
ENGINE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ENGINE)


class QuantitativeComparisonTests(unittest.TestCase):
    def minimal_payload(self):
        return {"schema_version": 2, "records": [
            {"id": "present", "source_role": "present_work", "metric": {"semantic_id": "m"},
             "quantity": {"value": 1, "unit": "u"}, "provenance": {"source_ref": "table"}},
            {"id": "prior", "source_role": "literature", "metric": {"semantic_id": "m"},
             "quantity": {"value": 2, "unit": "u"},
             "provenance": {"citation_key": "paper", "locator": "table 1"}}]}

    def test_v2_reuse_and_debug_equivalence(self):
        out = self.run_skill(self.minimal_payload(), {"figure_backbone": [], "key_findings": [
            {"finding": text} for text in ("The first computed quantity is 1 u.",
                                          "The second computed quantity is 2 u.",
                                          "The third computed quantity is 3 u.",
                                          "The fourth computed quantity is 4 u.")]})
        before = json.loads((out / "results_writer_digest_with_comparisons.json").read_text())
        writer = SCRIPT.parents[2] / "write-results-section/scripts/write_results_section.py"
        text_out = out.parent / "text"
        written = subprocess.run([sys.executable, str(writer), "--digest", str(out / "results_writer_digest_with_comparisons.json"),
                                  "--outdir", str(text_out), "--no-llm"], check=True, capture_output=True, text=True)
        self.assertNotIn("manuscript_context.json", written.stdout)
        self.assertEqual([p.name for p in text_out.iterdir()], ["results_section_text.json"])
        ENGINE.assemble(out.parent / "input.json", out, out.parent / "results_writer_digest.json", debug=True)
        self.assertEqual(len(list(out.iterdir())), 6)
        self.assertEqual(before, json.loads((out / "results_writer_digest_with_comparisons.json").read_text()))
        matrix = json.loads((out / "comparison_matrix.json").read_text())
        self.assertEqual(matrix["exclusions"], json.loads((out / "comparison_exclusions.json").read_text()))
        self.assertEqual(matrix["acquisition_audit"], json.loads((out / "evidence_acquisition_audit.json").read_text()))

    def test_experimental_records_require_linked_evidence(self):
        payload = self.minimal_payload()
        payload["records"][1]["source_role"] = "experimental_input"
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_skill(payload)

    def test_explicit_search_linkage_is_still_checked(self):
        payload = self.minimal_payload()
        payload["literature_search"] = {
            "performed": True, "searched_at": "2026-10-10", "topic_basis": "fixture",
            "queries": ["fixture"], "selection_rules": ["relevant source"],
            "cutoff": {"mode": "none"}, "sources": [], "no_eligible_sources_reason": "none found"}
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_skill(payload)

    def test_bad_digest_does_not_write_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, digest = root / "input.json", root / "digest.json"
            source.write_text(json.dumps(self.minimal_payload()))
            digest.write_text('[]')
            with self.assertRaisesRegex(ValueError, "results digest"):
                ENGINE.assemble(source, root / "out", digest)
            self.assertFalse((root / "out").exists())

    def run_skill(self, payload, results_digest=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        input_path = root / "input.json"
        outdir = root / "out"
        input_path.write_text(json.dumps(payload), encoding="utf-8")
        command = [
            sys.executable,
            str(SCRIPT),
            "--input",
            str(input_path),
            "--outdir",
            str(outdir),
        ]
        if results_digest is not None:
            digest_path = root / "results_writer_digest.json"
            digest_path.write_text(json.dumps(results_digest), encoding="utf-8")
            command.extend(["--results-digest", str(digest_path)])
        completed = subprocess.run(command, check=True, capture_output=True, text=True)
        self.assertIn("direct_comparisons", completed.stdout)
        return outdir

    def test_direct_contextual_incompatible_and_excluded_are_separated(self):
        present = {
            "id": "present-1",
            "source_role": "present_work",
            "status": "accepted",
            "metric": {"semantic_id": "metric.rate", "label": "Rate"},
            "quantity": {"value": 2.0, "unit": "per_s"},
            "conditions": {"temperature": 300},
            "reference_basis": {"definition": "basis-a"},
            "normalization_basis": {"definition": "site"},
            "provenance": {"source_ref": "accepted-results-table"},
        }

        def literature(record_id, temperature, reference_basis, locator="p. 1"):
            return {
                "id": record_id,
                "source_role": "literature",
                "status": "accepted",
                "metric": {"semantic_id": "metric.rate.alias", "label": "Rate"},
                "quantity": {"value": 120.0, "unit": "per_min"},
                "conditions": {"temperature": temperature},
                "reference_basis": {"definition": reference_basis},
                "normalization_basis": {"definition": "site"},
                "provenance": {
                    "source_ref": record_id,
                    "citation_key": record_id,
                    "locator": locator,
                },
            }

        payload = {
            "schema_version": 1,
            "records": [
                present,
                literature("lit-direct", 303, "basis-a"),
                literature("lit-contextual", 350, "basis-a"),
                literature("lit-incompatible", 300, "basis-b"),
                literature("lit-excluded", 300, "basis-a", locator=""),
            ],
            "semantic_aliases": {"metric.rate.alias": "metric.rate"},
            "unit_conversions": [
                {"from": "per_min", "to": "per_s", "scale": 1 / 60, "offset": 0}
            ],
            "metric_policies": [
                {
                    "semantic_id": "metric.rate",
                    "canonical_unit": "per_s",
                    "allow_direct": True,
                    "comparability_scope_confirmed": True,
                    "field_rules": [
                        {
                            "path": "reference_basis.definition",
                            "on_difference": "incompatible",
                            "on_missing": "incompatible",
                        },
                        {
                            "path": "normalization_basis.definition",
                            "on_difference": "incompatible",
                            "on_missing": "incompatible",
                        },
                        {
                            "path": "conditions.temperature",
                            "on_difference": "contextual",
                            "on_missing": "contextual",
                            "numeric_tolerance": 5,
                        },
                    ],
                    "operations": ["difference", "ratio", "percent_difference"],
                    "directionality": {"mode": "higher_is_favorable"},
                }
            ],
        }
        outdir = self.run_skill(payload, {"schema_version": 1, "key_findings": []})
        matrix = json.loads((outdir / "comparison_matrix.json").read_text())
        self.assertEqual(matrix["summary"]["direct_comparisons"], 1)
        self.assertEqual(matrix["summary"]["contextual_comparisons"], 1)
        self.assertEqual(matrix["summary"]["incompatible_comparisons"], 1)
        self.assertEqual(matrix["summary"]["excluded_records"], 1)

        pairs = {item["target_record_id"]: item for item in matrix["comparisons"]}
        direct = pairs["lit-direct"]
        self.assertEqual(direct["classification"], "direct")
        self.assertAlmostEqual(
            direct["computed_operations"]["difference_present_minus_target"],
            0.0,
        )
        self.assertTrue(direct["claim_permissions"]["directional_language"])
        contextual = pairs["lit-contextual"]
        self.assertEqual(contextual["classification"], "contextual")
        self.assertEqual(contextual["computed_operations"], {})
        self.assertFalse(contextual["claim_permissions"]["arithmetic_difference"])
        incompatible = pairs["lit-incompatible"]
        self.assertEqual(incompatible["classification"], "incompatible")

        enriched = json.loads((outdir / "results_writer_digest_with_comparisons.json").read_text())
        writer_digest = enriched["quantitative_literature_comparisons"]
        self.assertEqual(len(writer_digest["direct_comparisons"]), 1)
        self.assertEqual(len(writer_digest["contextual_comparisons"]), 1)
        self.assertNotIn("lit-incompatible", json.dumps(writer_digest))
        enriched = json.loads(
            (outdir / "results_writer_digest_with_comparisons.json").read_text()
        )
        self.assertIn("quantitative_literature_comparisons", enriched)
        self.assertEqual(len(list(outdir.iterdir())), 2)
        self.assertEqual(matrix["exclusions"]["excluded_records"][0]["record_id"], "lit-excluded")
        self.assertFalse(matrix["evidence_acquisition"]["literature_search_performed"])

    def test_missing_metric_policy_never_becomes_direct(self):
        payload = {
            "schema_version": 1,
            "records": [
                {
                    "id": "present",
                    "source_role": "present_work",
                    "metric": {"semantic_id": "metric.generic"},
                    "quantity": {"value": 1, "unit": "u"},
                    "provenance": {"source_ref": "table"},
                },
                {
                    "id": "literature",
                    "source_role": "literature",
                    "metric": {"semantic_id": "metric.generic"},
                    "quantity": {"value": 2, "unit": "u"},
                    "provenance": {
                        "source_ref": "paper",
                        "citation_key": "paper",
                        "locator": "table 1",
                    },
                },
            ],
            "semantic_aliases": {},
            "unit_conversions": [],
            "metric_policies": [],
        }
        outdir = self.run_skill(payload)
        matrix = json.loads((outdir / "comparison_matrix.json").read_text())
        self.assertEqual(matrix["summary"]["direct_comparisons"], 0)
        self.assertEqual(matrix["summary"]["contextual_comparisons"], 1)
        self.assertIn("metric_policy_missing", matrix["comparisons"][0]["reasons"])
        self.assertFalse(
            matrix["comparisons"][0]["claim_permissions"]["manuscript_eligible"]
        )
        writer_digest = json.loads(
            (outdir / "manuscript_comparison_digest.json").read_text()
        )
        self.assertEqual(writer_digest["contextual_comparisons"], [])

    def test_target_directionality_rewards_closer_value(self):
        payload = {
            "schema_version": 1,
            "records": [
                {
                    "id": "present",
                    "source_role": "present_work",
                    "metric": {"semantic_id": "metric.target-distance"},
                    "quantity": {"value": 0.1, "unit": "u"},
                    "conditions": {"mode": "same"},
                    "provenance": {"source_ref": "table"},
                },
                {
                    "id": "literature",
                    "source_role": "literature",
                    "metric": {"semantic_id": "metric.target-distance"},
                    "quantity": {"value": 0.5, "unit": "u"},
                    "conditions": {"mode": "same"},
                    "provenance": {
                        "source_ref": "paper",
                        "citation_key": "paper",
                        "locator": "figure 2",
                    },
                },
            ],
            "semantic_aliases": {},
            "unit_conversions": [],
            "metric_policies": [
                {
                    "semantic_id": "metric.target-distance",
                    "canonical_unit": "u",
                    "allow_direct": True,
                    "comparability_scope_confirmed": True,
                    "field_rules": [
                        {
                            "path": "conditions.mode",
                            "on_difference": "contextual",
                            "on_missing": "contextual",
                        }
                    ],
                    "operations": [],
                    "directionality": {
                        "mode": "target_is_favorable",
                        "target_value": 0,
                    },
                }
            ],
        }
        outdir = self.run_skill(payload)
        matrix = json.loads((outdir / "comparison_matrix.json").read_text())
        assessment = matrix["comparisons"][0]["directional_assessment"]
        self.assertEqual(assessment["favorability"], "present_favorable")


if __name__ == "__main__":
    unittest.main()
