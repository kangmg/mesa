---
name: render-adsorbate-structure-grid
description: Render validated slab/adsorbate structures as cropped images or labeled table grids using ASE and matplotlib.
---

Read `SKILL/figure/workflow.md`. This renders existing structures; it neither
optimizes them nor establishes convergence. Use an environment with ASE,
numpy, matplotlib and Pillow.

Run `scripts/build_grid_figure.py --input figure.json --output figure.png`.
For manifest fields, read `references/input-schema.md`. Rows/cols define labels;
cells specify structure, view, repeat and optional frame index (last by default).
Paths resolve against the manifest directory or base_dir. Missing cells use
empty=true; never invent structures. Include only concise row/column labels,
not captions or panel numbers. Standalone images use `scripts/structure_render.py`.

Views: top follows the surface normal; side_a/side_b follow cell a/b.
FixAtoms are marked with X in side views; show_fixed_halo overrides this.
Use a constraint-preserving format. Bonds require explicit adsorbate indices/
metadata or adsorbate_tag + ASE tags; no slab-slab bonds or inferred adsorbate
identity. POSCAR loses adsorbate metadata, so prefer matching traj/extxyz.
Rendering is not a source of measured distances.

Only final exports are saved by default. `--outdir CACHE` opts into persistent
renders; `--rerender` refreshes after renderer/source changes not reflected in mtime.
PDF/SVG contain raster structure panels with text labels, not vector atoms.
Inspect clipping, intended frames/views, labels and consistent scale/style;
never modify the input structures.
