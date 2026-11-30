---
name: build-slab-models
description: Build and validate clean slabs from accepted optimized bulk, preserving termination and cell provenance.
---

# Build clean slabs

Read `SKILL/modeling/workflow.md`. Use the local slabuilder geometry engine
(bulk/slab/gas only; adsorption belongs to the dedicated placement skills):

```bash
mamba run -n modeling python scripts/build_slab_model.py \
  --bulk-file path/to/optimized_bulk_POSCAR --miller 1 1 1 --outdir structures/slab
```

Use `--help` for sizing/backend options. This step neither fetches bulk nor
runs optimization or adsorption. Input must be the accepted optimized bulk
from the recipe. Carry unresolved bulk candidates separately, with unique
source-id filename stems, rather than silently selecting one.

Defaults: auto geometry backend, 70 target atoms, 7.5 Å lateral size, 8 Å
material thickness, 15 Å vacuum, 120-atom limit. Recipe-authorized requirements
may override sizing. Fix the bottom 48% of material thickness (fractional c,
independent of vacuum); `--fix-layers` overrides `--fix-ratio`.
Prefer compact, near-square cells; check actual backend geometry, not just
the estimator. These geometry backends are not calculation backends.

For polar/multicomponent or chemically ambiguous surfaces, enumerate with
`--all-terminations` and inspect termination_summary.json. Recommendations
favor nonpolar/dipole-safe, symmetric, stoichiometric slabs; they are safety
triage, not energy rankings. Return unresolved candidates to recipe-backed
screening. Omitted `--termination` uses the recommendation, not index zero.
Use `--termination N` only for a justified override and inspect selection
warnings. Nonstoichiometric compositions require `--allow-nonstoichiometric`.

Standardization normally reduces the bulk cell using geometry and species.
Use `--preserve-bulk-cell` for dopant/defect/magnetic patterns that reduction
would erase; Miller indices then refer to the exact input lattice. Do not
ignore warnings about differing same-species magnetic moments.

Validate atom count, cell, minimum distance, tags and constraints. Retain POSCAR
and metadata; `--write-extxyz` adds an optional structure/index-map export.
Handoff includes optimized-bulk provenance, source IDs/site moments, Miller
basis, termination, geometry backend, dimensions/vacuum, fixed atoms and
validation warnings. Retain termination_summary.json when screening candidates.
Generated structures alone establish no adsorption/surface energies or barriers.
