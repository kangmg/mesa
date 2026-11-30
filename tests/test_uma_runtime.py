"""Exercise ASE mechanics with a labeled test potential, never claim a UMA run."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("uma", ROOT / "SKILL/calculation/relax-uma-trajectory/scripts/uma.py")
UMA = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(UMA)


@unittest.skipUnless(importlib.util.find_spec("ase"), "Requires modeling runtime")
class RuntimeTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from ase import Atoms
        from ase.io import write
        from ase.calculators.calculator import Calculator, all_changes
        class Harmonic(Calculator):
            implemented_properties = ["energy", "forces", "stress"]
            sign = 1
            def calculate(self, atoms=None, properties=None, system_changes=all_changes):
                super().calculate(atoms, properties, system_changes)
                self.results = {"energy": float(self.sign * (atoms.positions ** 2).sum() / 2),
                                "forces": -self.sign * atoms.positions, "stress": np.zeros(6)}
        self.calculator = Harmonic()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.poscar = self.root / "POSCAR"
        self.atoms = Atoms("H2", positions=[[0, 0, 0], [0.3, 0, 0]], cell=[8, 8, 8], pbc=True)
        write(self.poscar, self.atoms, format="vasp")

    def run_calc(self, operation, settings=None, **kwargs):
        return UMA.run(operation, self.poscar, self.root / operation, settings,
                       calculator=self.calculator, **kwargs)

    def test_relax_convergence_and_minimal_files(self):
        from ase.io import read
        result = self.run_calc("relax")
        self.assertEqual(result["status"], "success", result)
        self.assertLess(result["results"]["final_max_force_ev_per_a"], 0.05)
        self.assertEqual(len(result["artifacts"]), 3)
        self.assertTrue(result["backend"].startswith("injected:"))
        self.assertEqual(result["settings"]["uma"]["task_name"], "oc20")
        self.assertGreater(len(read(self.root / "relax/relax.traj", index=":")), 1)
        self.assertEqual(json.loads((self.root / "relax/results/uma_relax_traj.json").read_text()), result)
        with self.assertRaises(FileExistsError):
            self.run_calc("relax")

    def test_step_limit_not_success(self):
        result = self.run_calc("relax", {"relaxation": {"steps": 1, "fmax": 1e-12}})
        self.assertEqual(result["status"], "nonconverged")
        self.assertFalse(result["results"]["converged"])

    def test_relax_matches_archived_runner_numerics(self):
        import tarfile
        import types
        from unittest.mock import patch
        archive = ROOT / "project/mesa_refactor/pre_uma_unification_20261010.tar.gz"
        with tarfile.open(archive) as bundle:
            source = bundle.extractfile("SKILL/calculation/relax-uma-trajectory/EXTSKILL/uma_relax_traj_runner.py").read()
        old = types.ModuleType("old_uma_runner")
        exec(compile(source, "archived_runner", "exec"), old.__dict__)
        config = UMA.resolve("relax", {}) | {"input_poscar": str(self.poscar), "outputs": {}}
        config_path = self.root / "old_settings.json"
        config_path.write_text(json.dumps(config))
        with patch.object(old, "_build_uma_calculator", return_value=type(self.calculator)()):
            previous = old.run(config_path, {"workdir": str(self.root / "old")})
        current = self.run_calc("relax")
        self.assertEqual(previous["data"]["results"], current["results"])

    def test_cell_relaxation_supported(self):
        result = self.run_calc("relax", {"relaxation": {"relax_type": "cell"}})
        self.assertEqual(result["status"], "success", result)

    def test_vibration_imaginary_and_combined_raw_forces(self):
        self.calculator.sign = -1
        result = self.run_calc("vib", {"vibration": {"indices": [1]}})
        self.assertEqual(result["status"], "success", result)
        self.assertEqual(result["results"]["n_imaginary_modes"], 3)
        self.assertTrue(all(f < 0 for f in result["results"]["frequencies_cm_minus_1"]))
        self.assertTrue(result["warnings"])
        self.assertEqual(len(result["artifacts"]), 2)
        cache = json.loads((self.root / "vib/vib_cache/combined.json").read_text())
        self.assertIn("eq", cache)
        self.assertEqual(len(cache), 7)  # equilibrium + +/- x/y/z, not discarded

    def test_fixed_atoms_preserved_and_selected(self):
        from ase.constraints import FixAtoms
        from ase.io import write, read
        self.atoms.set_constraint(FixAtoms(indices=[0]))
        write(self.poscar, self.atoms, format="vasp")
        result = self.run_calc("vib", dry_run=True)
        self.assertEqual(result["settings"]["vibration"]["indices"], [1])
        self.assertFalse((self.root / "vib").exists())
        self.run_calc("relax", {"relaxation": {"constraints": [{"type": "fix_atoms_indices", "indices": [1]}]}})
        atoms = read(self.root / "relax/relaxed/POSCAR")
        self.assertEqual(sorted(atoms.constraints[0].get_indices()), [0, 1])
        with self.assertRaises(ValueError):
            self.run_calc("vib", {"vibration": {"indices": [0]}}, dry_run=True)

    def test_invalid_settings_rejected_before_writing(self):
        for settings in ({"vibration": {"indices": [99]}}, {"vibration": {"delta": -1}},
                         {"vibration": {"indices": [1, 1]}}, {"wrong": {}}):
            with self.assertRaises(ValueError):
                self.run_calc("vib", settings, dry_run=True)
        self.assertFalse((self.root / "vib").exists())

    def test_calculation_failure_leaves_evidence(self):
        from unittest.mock import patch
        with patch.object(UMA, "calculate", side_effect=RuntimeError("test failure")):
            result = self.run_calc("relax")
        self.assertEqual(result["status"], "failure")
        self.assertEqual(result["errors"][0]["message"], "test failure")
        self.assertTrue((self.root / "relax/results/uma_relax_traj.json").is_file())

    def test_methods_reads_embedded_settings_without_batch_reports(self):
        spec = importlib.util.spec_from_file_location("methods", ROOT / "SKILL/manuscript/methods/collect-methods-evidence/scripts/collect_methods_evidence.py")
        methods = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(methods)
        result = self.run_calc("relax", {"relaxation": {"steps": 1, "fmax": 1e-12}})
        minimal = {"sections": [{"section_id": s, "project_details": {}} for s in
                              ("geometry_optimization", "vibrational_free_energy_corrections")]}
        methods.attach_runtime_settings(minimal, self.root)
        self.assertNotIn("actual_runtime_settings", minimal["sections"][0]["project_details"])
        # Synthetic UMA metadata fixture, not a claim that the injected run used UMA.
        result["backend"] = "UMA"
        (self.root / "relax/results/uma_relax_traj.json").write_text(json.dumps(result))
        methods.attach_runtime_settings(minimal, self.root)
        groups = minimal["sections"][0]["project_details"]["actual_runtime_settings"]
        self.assertEqual(groups[0]["execution_status"], "nonconverged")
        self.assertEqual(groups[0]["settings"]["relaxation"]["fmax"], 1e-12)
        self.assertEqual(len(groups[0]["sources"]), 1)


if __name__ == "__main__":
    unittest.main()
