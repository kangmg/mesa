import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "SKILL/analysis/evaluate-energy-diagram/MYSKILL/reaction_energy_evaluation.py"


class EnergyOutputTest(unittest.TestCase):
    def evaluate(self, root, **options):
        source, output = root / "input.json", root / "output.json"
        source.write_text(json.dumps({"reaction_type": "HER", "energy_data": {
            "steps": ["*", "H*"], "energies": {"A": [0, .1], "B": [0, -.1]}}, **options}))
        subprocess.run([sys.executable, str(SCRIPT), "--input", str(source), "--output", str(output)], check=True, capture_output=True)
        result = json.loads(output.read_text())
        self.assertNotEqual(result["status"], "failure", result["errors"])
        return result

    def test_optional_report_does_not_change_science(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            minimal = self.evaluate(root)
            verbose = self.evaluate(root, include_markdown_report=True)
            self.assertNotIn("markdown_report", minimal["data"])
            self.assertTrue(verbose["data"].pop("markdown_report"))
            self.assertEqual(minimal["data"], verbose["data"])
            requested = self.evaluate(root, report_path=str(root / "report.md"))
            self.assertEqual((root / "report.md").read_text(), requested["data"]["markdown_report"])

    def test_tied_ranking_routes_to_existing_skill(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = self.evaluate(Path(temporary))
            handoff = result["data"]["skill_handoff"]
            self.assertTrue(handoff["triggered"])
            self.assertEqual(handoff["target_skill"], "plot-energy-diagram")
            self.assertTrue((ROOT / handoff["target_skill_path"] / "SKILL.md").is_file())

    def test_experimental_text_is_not_heuristically_promoted_to_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = self.evaluate(Path(temporary), raw_text="Fake catalyst measured 10 mV",
                energy_data={"steps": ["*", "H*"], "energies": {"A": [0, .1], "B": [0, .5]}})
            self.assertEqual(result["status"], "success")
            self.assertNotIn("experiment_context", result["data"])
            self.assertNotIn("experiment_comparison", result["data"])
            context = {"materials": [{"label": "declared source"}]}
            result = self.evaluate(Path(temporary), experiment_context=context)
            self.assertEqual(result["data"]["experiment_context"], context)
