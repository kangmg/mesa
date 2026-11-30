"""Contract and atom-conservation checks for the single-module balancer."""
import contextlib
import importlib.util
import io
from pathlib import Path
import random
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
REL = Path("SKILL/calculation/balance-reaction-pathway/tools/main.py")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BalanceCoreTest(unittest.TestCase):
    def setUp(self):
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            self.core = load(ROOT / REL, "balance_core")
        self.assertEqual(captured.getvalue(), "")

    def test_matches_previous_engine_and_conserves_atoms(self):
        baseline = ROOT.parent / "mesa_cu" / REL
        if not baseline.exists():
            self.skipTest("Previous checkout unavailable")
        package = types.ModuleType("old_balance")
        package.__path__ = [str(baseline.parent)]
        sys.modules["old_balance"] = package
        with contextlib.redirect_stdout(io.StringIO()):
            old = load(baseline, "old_balance.main")
        rng = random.Random(17)
        species = ["HNO3(g)", "*NO3", "*NO2", "*NO", "*NOH", "*N", "*NH", "*NH2", "NH3(g)",
                   "CO(g)", "H2O(g)", "0.5H2(g)", "*CO+2*H", "-0.5H2(g)"]
        for _ in range(200):
            pathway = ">".join(rng.choices(species, k=5))
            ref = rng.randrange(5)
            actual = self.core.run(pathway, "ElectroChem", ref)
            self.assertEqual(actual, old.run(pathway, "ElectroChem", ref))
            counts = [self.core.count_elements(s["balanced_state"]) for s in actual["states"]]
            self.assertTrue(all(c == counts[0] for c in counts))

    def test_rejects_missing_states_phases_and_unsupported_elements(self):
        for pathway in ("*H", "*H>>H2(g)", "*H>", "*H+>H2(g)", "H>H2(g)", "*Fe>H2(g)"):
            with self.subTest(pathway=pathway), self.assertRaises(ValueError):
                self.core.run(pathway, "ElectroChem")
        with self.assertRaises(ValueError):
            self.core.run("*H>H2(g)", "thermal")

    def test_slab_normalization(self):
        states = self.core.run("HNO3(g)>*NO3", "ElectroChemistry")["states"]
        self.assertEqual([s["slab_count"] for s in states], [1.0, 0.0])
