"""Minimal endpoint artifacts retain scientific rejection and raw provenance."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

try:
    import numpy as np
    from ase import Atoms
    from ase.calculators.singlepoint import SinglePointCalculator
    from ase.io import write
    MODELING = True
except ImportError:
    MODELING = False

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "SKILL/calculation/analyze-relaxation-results/scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(MODELING, "Requires modeling runtime")
class EndpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def analyze(self, force=0.01, review=None, final_distance=0.74, forces=True, inline=False):
        frames = []
        for i, distance in enumerate((0.74, final_distance)):
            atoms = Atoms("H2", positions=[[0, 0, 0], [distance, 0, 0]], cell=[10]*3)
            values = {"energy": -1.0-i*0.01}
            if forces:
                values["forces"] = np.full((2, 3), force / np.sqrt(3))
            atoms.calc = SinglePointCalculator(atoms, **values)
            frames.append(atoms)
        write(self.root / "relax.traj", frames)
        (self.root / "uma_relax_traj.json").write_text(json.dumps({
            "settings": {"relaxation": {"fmax": 0.03, "steps": 1}}, "results": {"n_steps": 1}}))
        out = self.root / "analysis"
        args = [sys.executable, str(SCRIPTS / "analyze_relaxation_result.py"),
                "--input", str(self.root), "--outdir", str(out)]
        if review:
            if inline:
                args += ["--visual-review", "-"]
            else:
                path = self.root / "review.json"
                path.write_text(json.dumps(review))
                args += ["--visual-review", str(path)]
        run = subprocess.run(args, input=json.dumps(review) if inline else None, capture_output=True, text=True)
        self.assertIn(run.returncode, (0, 3), run.stderr)
        self.assertEqual([p.name for p in out.iterdir()], ["analysis_summary.json"])
        return json.loads((out / "analysis_summary.json").read_text())

    def test_default_one_file_uses_actual_uma_limits(self):
        result = self.analyze()
        self.assertEqual(result["verdict"], "pass")
        self.assertEqual(result["visual_validation"]["status"], "not_requested")
        self.assertEqual(result["convergence"]["fmax_threshold"], 0.03)
        self.assertEqual(len(result["metrics"]), 2)

    def test_explicit_pass_cannot_upgrade_nonconvergence(self):
        result = self.analyze(force=0.2, review={"verdict": "pass", "reason": "Geometry inspected"})
        self.assertEqual(result["verdict"], "fail")
        self.assertTrue(result["convergence"]["nsw_reached"])

    def test_explicit_fail_downgrades_converged_result(self):
        result = self.analyze(review={"verdict": "fail", "reason": "Wrong adsorption site"})
        self.assertEqual(result["deterministic_verdict"], "pass")
        self.assertEqual(result["verdict"], "fail")

    def test_inline_review_is_retained_without_sidecar(self):
        review = {"verdict": "fail", "reason": "Wrong adsorption site"}
        result = self.analyze(review=review, inline=True)
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(result["visual_validation"]["review"], review)
        self.assertIsNone(result["visual_validation"]["review_path"])
        self.assertFalse((self.root / "review.json").exists())

    def test_broken_bond_is_not_silently_passed(self):
        result = self.analyze(final_distance=4)
        self.assertEqual(result["verdict"], "warn")
        self.assertTrue(result["anomalies"]["dissociation_suspected"])

    def test_missing_forces_fails(self):
        self.assertEqual(self.analyze(forces=False)["verdict"], "fail")

    def test_clean_retry_does_not_require_llm_review(self):
        summary = self.analyze(force=0.2)
        decide = load("decide_relaxation_revision").decide
        config = {"relaxation": {"steps": 1}}
        self.assertEqual(decide(summary, config), (True, []))
        summary["anomalies"]["comparable"] = False
        self.assertFalse(decide(summary, config)[0])

    def test_batch_one_file_and_invalid_verdict_fail_closed(self):
        summary = self.analyze()
        gate = load("gate_calculation_evidence")
        item = {"summary": summary, "summary_path": self.root / "analysis/analysis_summary.json"}
        self.assertEqual(gate.gate_item(item, self.root, strict_visual=False)["acceptance_state"], "accepted")
        self.assertEqual(gate.gate_item(item, self.root, strict_visual=True)["acceptance_state"], "failed")
        summary["verdict"] = "invalid"
        self.assertEqual(gate.gate_item(item, self.root, strict_visual=False)["acceptance_state"], "failed")
        out = self.root / "batch"
        subprocess.run([sys.executable, str(SCRIPTS / "gate_calculation_evidence.py"),
                        "--analysis-root", str(self.root), "--outdir", str(out)],
                       check=True, capture_output=True)
        self.assertEqual([p.name for p in out.iterdir()], ["evidence_readiness_summary.json"])


if __name__ == "__main__":
    unittest.main()
