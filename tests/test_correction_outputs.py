import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "SKILL/analysis/correct-dft-energy/skills"


class CorrectionOutputTest(unittest.TestCase):
    def test_complete_bookkeeping_preserved_with_optional_exports(self):
        for mode, expected in (("oer", 8), ("no3rr", 9)):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temporary:
                path = ROOT / f"assemble-{mode}-energy-corrections/scripts/compute_{mode}_corrections.py"
                spec = importlib.util.spec_from_file_location(f"corrections_{mode}", path)
                module = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = module
                spec.loader.exec_module(module)
                result = {key: [] for key in ("descriptors", "activity_ranking", "pathway_descriptors", "pathway_ranking",
                    "step_table", "profile_table", "warnings", "nitrate_adsorption_diagnostics")}
                result["reference_policy"] = {"source": "synthetic output fixture", "value": 1.23456789123}
                out = Path(temporary)
                module.write_outputs(out, result)
                self.assertEqual(len(list(out.iterdir())), 1)
                primary = out / f"{mode}_bookkeeping.json"
                before = primary.read_bytes()
                self.assertEqual(json.loads(before), result)
                module.write_outputs(out, result, export_tables=True)
                self.assertEqual(len(list(out.iterdir())), expected)
                self.assertEqual(primary.read_bytes(), before)
