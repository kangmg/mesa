---
name: import-bulk-structure
description: Resolve recipe-authorized bulk sources from Materials Project, local files or deterministic crystallography, preserving candidate and site provenance.
---

# Resolve source bulk

Read `SKILL/modeling/workflow.md`. Produce an unoptimized bulk artifact and
metadata; optimization, slab generation and adsorption are downstream steps.
This skill owns Materials Project retrieval; slab building must reuse the
accepted optimized bulk instead of fetching a fresh source.

Use the vendored `slabuilder.fetch_bulk_structures` API, with MP_API_KEY or
PMG_MAPI_KEY from DEPENDENCY/.env:

```python
from slabuilder import fetch_bulk_structures
entries = fetch_bulk_structures("mp-2815", search_mode="material_id")
# Composition search: search_mode="formula", "chemsys", or "elements".
```

Prefer the recipe's exact MP ID. Otherwise match its space group/prototype/
polytype before considering energy_above_hull and formation_energy. Never
choose the first formula match when crystal structures differ. Record all
considered candidates and selection reasons. Near-degenerate candidates
(roughly 0.01 eV/atom) need evidence, not an arbitrary tie-break: compare
simulated XRD against extracted reported peaks when available, or use
literature evidence. Carry unresolved candidates as separate bulk artifacts
through optimization/slab construction; do not merge them.

Register an authorized local/code-generated structure when available.
Direct creation requires recipe-supplied lattice, prototype/site definitions
or a deterministic generation rule. Do not invent missing crystallography;
return missing requirements to recipe/execution handling.

Name each artifact `{formula}_{source_id}` (MP ID, original stem or generator
label), unless the recipe supplies a unique name. Generic bulk/POSCAR stems
can collide in downstream candidate slab generation.
Metadata retains recipe/procedure IDs, source type/identifier, composition,
selection record, MP stability and space group, site-aligned initial_magmoms,
creation inputs/command/timestamp, paths and caveats. Hand all unresolved
candidate paths and metadata to bulk optimization. Source import does not
choose a calculation backend or imply optimization/convergence.
