from __future__ import annotations

import subprocess
import sys
import unittest

from ase.build import fcc111

from slabuilder import build_adsorbate_atoms, generate_slab
from pymatgen.core import Lattice, Structure
import numpy as np
from slabuilder.structure_understanding import validate_structure_packet


class AdsorbateBuilderTests(unittest.TestCase):
    def test_h2_adsorbate_is_supported_for_hor(self) -> None:
        atoms = build_adsorbate_atoms("H2")
        self.assertEqual(atoms.get_chemical_formula(), "H2")
        self.assertEqual(atoms.info.get("adsorbate_builder"), "ase")

    def test_molecules(self):
        for name, formula in (("H2O", "H2O"), ("NH3", "H3N"), ("CO", "CO")):
            with self.subTest(name=name):
                atoms = build_adsorbate_atoms(name)
                self.assertEqual(atoms.get_chemical_formula(), formula)
                self.assertTrue(np.isfinite(atoms.positions).all())

    def test_import_is_lazy(self):
        subprocess.run([sys.executable, "-c", "import slabuilder,sys; assert 'slabuilder.adsorption' not in sys.modules; assert 'slabuilder.slab_gen' not in sys.modules"], check=True)

    def test_clean_slab_and_invalid_metadata(self):
        slab = fcc111("Cu", size=(2, 2, 3), vacuum=8)
        self.assertTrue(validate_structure_packet(slab)["passed"])
        record = {"source_site": {"surface_atom_indices": [len(slab)]}}
        self.assertFalse(validate_structure_packet(slab, record=record)["passed"])

    def test_overlapping_atoms_fail(self):
        slab = fcc111("Cu", size=(2, 2, 3), vacuum=8)
        slab.positions[1] = slab.positions[0]
        self.assertFalse(validate_structure_packet(slab)["passed"])

    def test_generate_pymatgen_slab(self):
        bulk = Structure.from_spacegroup("Fm-3m", Lattice.cubic(3.6), ["Cu"], [[0, 0, 0]])
        results = generate_slab(bulk, (1, 1, 1), backend="pymatgen", supercell=(1, 1), n_layers_override=3)
        self.assertTrue(results)
        for result in results:
            self.assertTrue(validate_structure_packet(result.ase_atoms, record={"kind": "slab"})["passed"])
            self.assertTrue(result.ase_atoms.constraints)


if __name__ == "__main__":
    unittest.main()
