"""Shared bookkeeping boundaries and optional pre-refactor numerical regression."""
import ast
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "SKILL/_shared"))
from energy_records import EnergyRecords, aggregate_evidence_state, parse_correction_args


def engine_path(mode):
    return ROOT / f"SKILL/analysis/correct-dft-energy/skills/assemble-{mode}-energy-corrections/scripts/compute_{mode}_corrections.py"


def load_engine(mode):
    spec = importlib.util.spec_from_file_location("test_engine_" + mode, engine_path(mode))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class EnergyCoreTests(unittest.TestCase):
    def test_reject_nonfinite_and_double_counted_energy(self):
        records = EnergyRecords()
        for record in ({"free_energy_ev": float("nan")}, {"electronic_energy_ev": float("inf")},
                       {"free_energy_ev": 1, "corrections_ev": {"zpe": .1}},
                       {"free_energy_ev": 1, "corrections_ev": []}):
            with self.subTest(record=record), self.assertRaises(ValueError):
                records.resolve(record, "state")

    def test_empty_evidence_is_unknown(self):
        self.assertEqual(aggregate_evidence_state({}), "unknown")
        self.assertEqual(aggregate_evidence_state({"a": {"evidence_acceptance_state": "failed"}}), "failed")

    def test_cli_overrides_keep_case_sensitive_contract(self):
        for mode in ("oer", "no3rr"):
            with patch.object(sys, "argv", ["compute", "--input", "in.json", "--outdir", "out", "--ph", "7", "--temperature-k", "310"]):
                args = parse_correction_args(mode)
                self.assertEqual(args.overrides["pH"], 7)
                self.assertEqual(args.overrides["temperature_K"], 310)

    def test_one_default_output_and_explicit_table_exports(self):
        for mode, count in (("oer", 8), ("no3rr", 9)):
            module = load_engine(mode)
            fixture = engine_path(mode).parent.parent / f"assets/example_{mode}_input.json"
            result = module.compute_bookkeeping(json.loads(fixture.read_text()))
            with tempfile.TemporaryDirectory() as directory:
                out = Path(directory)
                module.write_outputs(out, result)
                self.assertEqual(len(list(out.iterdir())), 1)
                module.write_outputs(out, result, export_tables=True)
                self.assertEqual(len(list(out.iterdir())), count)

    def test_archived_engines_match_all_result_fields(self):
        archive = ROOT / "project/mesa_refactor/pre_research_core_A_20261010.tar.gz"
        if not archive.exists():
            self.skipTest("Optional pre-refactor archive unavailable")
        with tarfile.open(archive) as old:
            for mode in ("oer", "no3rr"):
                path = engine_path(mode)
                previous = types.ModuleType("previous_" + mode)
                previous.__file__ = str(path)
                exec(compile(old.extractfile(str(path.relative_to(ROOT))).read(), str(path), "exec"), previous.__dict__)
                current = load_engine(mode)
                base = json.loads((path.parent.parent / f"assets/example_{mode}_input.json").read_text())
                for electrode in ("RHE", "SHE"):
                    for ph in (0, 7, 14):
                        for state in ("accepted", "accepted-with-caveat", "failed"):
                            payload = copy.deepcopy(base)
                            payload["conditions"].update(reference_electrode=electrode, pH=ph, potential_v=-.3)
                            payload["motifs"][0]["states"]["clean"]["evidence_acceptance_state"] = state
                            with self.subTest(mode=mode, electrode=electrode, ph=ph, state=state):
                                self.assertEqual(current.compute_bookkeeping(payload), previous.compute_bookkeeping(payload))

    def test_retained_model_functions_are_unchanged(self):
        archive = ROOT / "project/mesa_refactor/pre_research_core_A_20261010.tar.gz"
        if not archive.exists():
            self.skipTest("Optional pre-refactor archive unavailable")
        with tarfile.open(archive) as old:
            for name in ("adsorption.py", "structure_understanding.py", "slab_gen.py"):
                path = Path("ENVIRONMENT/build_tools/slabuilder") / name
                prior = ast.parse(old.extractfile(str(path)).read())
                definitions = {n.name: ast.dump(n) for n in prior.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
                for node in ast.parse((ROOT / path).read_text()).body:
                    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                        self.assertEqual(ast.dump(node), definitions[node.name], node.name)


if __name__ == "__main__":
    unittest.main()
