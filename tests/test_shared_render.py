"""Run with the modeling Python for numerical rendering checks."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AVAILABLE = all(importlib.util.find_spec(name) for name in ("numpy", "ase", "matplotlib"))


def load(relative, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(AVAILABLE, "Requires the modeling runtime")
class SharedRenderTest(unittest.TestCase):
    def setUp(self):
        self.grid = load("SKILL/figure/render-adsorbate-structure-grid/scripts/render_core.py", "grid_core")
        self.review = load("SKILL/calculation/analyze-relaxation-results/scripts/render_core.py", "review_core")

    def test_both_consumers_share_functions(self):
        self.assertIs(self.grid.draw_frame, self.review.draw_frame)
        self.assertIs(self.grid.compute_bonds, self.review.compute_bonds)

    def test_no_bonds_without_adsorbate_metadata(self):
        from ase import Atoms
        atoms = Atoms("H2", positions=[[0, 0, 0], [0, 0, .74]])
        self.assertEqual(self.grid.compute_bonds(atoms), [])

    def test_frame_and_fixed_atom_render(self):
        import numpy as np
        from ase import Atoms
        from ase.constraints import FixAtoms
        import matplotlib.pyplot as plt
        atoms = Atoms("H2", positions=[[0, 0, 0], [.74, 0, 0]], cell=[4, 4, 4])
        atoms.set_constraint(FixAtoms(indices=[0]))
        frame = self.grid.camera_frame([0, 0, 1], [0, 1, 0])
        np.testing.assert_allclose(np.array(frame) @ np.array(frame).T, np.eye(3))
        self.assertEqual(self.grid.fixed_indices(atoms), [0])
        bounds = self.grid.frame_bounds([atoms], frame, atom_scale=.72)
        fig, ax = self.grid.figure_for_bounds(bounds, 200, 200)
        try:
            self.grid.draw_frame(ax, atoms, frame)
            fig.canvas.draw()
            self.assertGreater(np.asarray(fig.canvas.buffer_rgba()).std(), 0)
        finally:
            plt.close(fig)
