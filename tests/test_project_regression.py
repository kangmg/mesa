"""Read-only historical fixtures; all generated artifacts live in temporary dirs."""
import hashlib
import csv
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "mesa_cu"
SOURCE = ROOT / "project/mg/strategy_execution/S4_explicit_recipe_R1/P003/calculations/C002/execution/units/E006/relaxations/Re_basal_0001/relaxed/POSCAR"
GRID = Path("SKILL/figure/render-adsorbate-structure-grid/scripts/build_grid_figure.py")


@unittest.skipUnless(BASE.is_dir() and SOURCE.is_file(), "Historical reference checkout/input unavailable")
class HistoricalRegression(unittest.TestCase):
    def setUp(self):
        self.digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def tearDown(self):
        self.assertEqual(self.digest, hashlib.sha256(SOURCE.read_bytes()).hexdigest())

    @unittest.skipUnless(importlib.util.find_spec("ase"), "Requires modeling runtime")
    def test_unified_runtime_historical_input_dry_run(self):
        spec = importlib.util.spec_from_file_location("uma_runtime", ROOT / "SKILL/calculation/relax-uma-trajectory/scripts/uma.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for operation in ("relax", "vib"):
            result = module.run(operation, SOURCE, self.work / operation, dry_run=True)
            self.assertEqual(result["status"], "planned")
            self.assertEqual(result["settings"]["uma"]["task_name"], "oc20")
            self.assertFalse((self.work / operation).exists())

    @unittest.skipUnless(importlib.util.find_spec("ase"), "Requires modeling runtime")
    def test_analyzer_preserves_numerics_without_markdown(self):
        script = Path("SKILL/calculation/analyze-relaxation-results/scripts/analyze_relaxation_result.py")
        trajectory = SOURCE.parent.parent / "relax.traj"
        results = []
        for label, root in (("old", BASE), ("new", ROOT)):
            out = self.work / label
            run = subprocess.run([sys.executable, str(root / script), "--input", str(trajectory),
                "--outdir", str(out), "--no-visual"], capture_output=True, text=True)
            self.assertIn(run.returncode, (0, 3), run.stderr)
            results.append(json.loads((out / "analysis_summary.json").read_text()))
        for key in ("deterministic_verdict", "anchor", "convergence", "anomalies", "diagnosis", "selected_frames"):
            self.assertEqual(results[0][key], results[1][key])
        self.assertEqual(results[1]["verdict"], results[1]["deterministic_verdict"])
        with (self.work / "old/metrics.csv").open() as handle:
            old_metrics = list(csv.DictReader(handle))
        self.assertEqual(len(old_metrics), len(results[1]["metrics"]))
        for old, new in zip(old_metrics, results[1]["metrics"]):
            for key, value in old.items():
                if value:
                    if isinstance(new[key], (float, int)):
                        self.assertAlmostEqual(float(value), float(new[key]))
                    else:
                        self.assertEqual(value, new[key])
                else:
                    self.assertIsNone(new.get(key))
        self.assertEqual([p.name for p in (self.work / "new").iterdir()], ["analysis_summary.json"])

    @unittest.skipUnless(importlib.util.find_spec("ase") and importlib.util.find_spec("matplotlib"), "Requires modeling runtime")
    def test_grid_pixels_and_output_count(self):
        import numpy as np
        from PIL import Image
        manifest = self.work / "input.json"
        manifest.write_text(json.dumps({
            "rows": [{"label": "Re(0001)"}],
            "cols": [{"label": v} for v in ("top", "side_a", "side_b")],
            "defaults": {"width": 180, "height": 180},
            "cells": [{"row": 0, "col": i, "view": v, "structure": str(SOURCE)}
                      for i, v in enumerate(("top", "side_a", "side_b"))],
        }))
        images, counts = [], []
        for label, root in (("old", BASE), ("new", ROOT)):
            out = self.work / label / "grid.png"
            subprocess.run([sys.executable, str(root / GRID), "--input", str(manifest), "--output", str(out)],
                           check=True, capture_output=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "MPLBACKEND": "Agg"})
            with Image.open(out) as image:
                images.append(np.array(image.convert("RGBA")))
            counts.append(sum(p.is_file() for p in out.parent.rglob("*")))
        np.testing.assert_array_equal(*images)
        self.assertEqual(counts, [10, 1])


if __name__ == "__main__":
    unittest.main()
