from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/record_missing_evidence.py"


class RecordMissingEvidenceTest(unittest.TestCase):
    def test_requires_terminal_mdr_and_does_not_write_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt = root / "execution/units/E001-R2"
            attempt.mkdir(parents=True)
            diagnosis = attempt / "execution_diagnosis.json"
            diagnosis.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "execution_unit_id": "E001",
                        "diagnosis_status": "complete",
                        "verdict": "fail",
                    }
                ),
                encoding="utf-8",
            )
            decision = attempt / "repair_decision.json"
            decision.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "execution_unit_id": "E001",
                        "source_diagnosis": str(diagnosis.relative_to(root)),
                        "decision": "escalate",
                    }
                ),
                encoding="utf-8",
            )
            spec = self.write_spec(root, diagnosis, decision)

            output = attempt / "missing_evidence.json"
            result = self.run_recorder(root, spec, output)

            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse((attempt / "execution_manifest.json").exists())
            record = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(record["source_diagnosis"], str(diagnosis.relative_to(root)))
            self.assertEqual(
                record["source_repair_decision"], str(decision.relative_to(root))
            )
            self.assertEqual(
                {path.name for path in attempt.iterdir()},
                {
                    "execution_diagnosis.json",
                    "repair_decision.json",
                    "missing_evidence.json",
                },
            )

    def test_rejects_nonterminal_repair_decision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt = root / "execution/units/E001"
            attempt.mkdir(parents=True)
            diagnosis = attempt / "execution_diagnosis.json"
            diagnosis.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "execution_unit_id": "E001",
                        "diagnosis_status": "complete",
                        "verdict": "fail",
                    }
                ),
                encoding="utf-8",
            )
            decision = attempt / "repair_decision.json"
            decision.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "execution_unit_id": "E001",
                        "source_diagnosis": str(diagnosis.relative_to(root)),
                        "decision": "repair_once",
                    }
                ),
                encoding="utf-8",
            )
            spec = self.write_spec(root, diagnosis, decision)

            result = self.run_recorder(root, spec, attempt / "missing_evidence.json")

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must be terminal", result.stderr)

    def test_rejects_output_outside_terminal_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt = root / "execution/units/E001-R2"
            attempt.mkdir(parents=True)
            diagnosis = attempt / "execution_diagnosis.json"
            diagnosis.write_text(
                json.dumps(
                    {
                        "execution_unit_id": "E001",
                        "diagnosis_status": "complete",
                        "verdict": "fail",
                    }
                ),
                encoding="utf-8",
            )
            decision = attempt / "repair_decision.json"
            decision.write_text(
                json.dumps(
                    {
                        "execution_unit_id": "E001",
                        "source_diagnosis": str(diagnosis.relative_to(root)),
                        "decision": "escalate",
                    }
                ),
                encoding="utf-8",
            )
            spec = self.write_spec(root, diagnosis, decision)

            result = self.run_recorder(
                root, spec, root / "execution/missing_evidence.json"
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must be beside", result.stderr)

    @staticmethod
    def write_spec(root: Path, diagnosis: Path, decision: Path) -> Path:
        spec = root / "missing_evidence_spec.json"
        spec.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "strategy_id": "S1",
                    "procedure_id": "P001",
                    "execution_unit_id": "E001",
                    "source_recipe": "S1_explicit_recipe/P001/calculations/C001/recipe.json",
                    "source_diagnosis": str(diagnosis.relative_to(root)),
                    "source_repair_decision": str(decision.relative_to(root)),
                    "status": "blocked",
                    "reason": "Required source data are unavailable.",
                    "not_substituted_with_proxy": True,
                    "requirements": [
                        {
                            "calculation_id": "C001",
                            "label": "required calculation",
                            "status": "blocked",
                            "missing_artifacts": ["required_source_data"],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        return spec

    @staticmethod
    def run_recorder(root: Path, spec: Path, output: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--input",
                str(spec),
                "--output",
                str(output),
                "--project-root",
                str(root),
            ],
            check=False,
            capture_output=True,
            text=True,
        )


if __name__ == "__main__":
    unittest.main()
