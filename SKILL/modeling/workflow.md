# Modeling workflow

Read the root workflow and active project profile. Model only the assigned
recipe/plan task, using recipe_index.json, execution_plan.json and its P/C
contracts. Save structures and metadata in the plan-assigned E directory;
shared E outputs are linked by every consuming C, not copied into new attempts.

## Dependency and evidence

Bulk import/create → bulk optimization → slab build → clean-slab optimization
→ adsorbate placement. Required predecessors must be accepted and traceable.
Missing prerequisites return to recipe/execution handling; never silently
substitute a fresh source, bypass validation or edit generated recipe status.

- `import-bulk-structure` owns MP retrieval and local/generated bulk registration.
  Direct creation requires sufficient recipe crystallography, not guessed data.
- `build-slab-models` consumes the accepted optimized bulk; it does not fetch MP.
- `build-gas-phase-models` creates required isolated reference molecules.
- `place-adsorbates-with-mjs-lightweight` owns placement routes below.
- `propose-surface-models-from-literature` is for evidence-led model proposals.

Choose adsorption sites from existing papers and targeted web search when needed,
before building structures. Default to at most four candidates per slab/adsorbate,
not all site/environment combinations. No selection rationale, expansion report,
or separate search handoff is required. Put only executable choices in the recipe
or CLI. Larger sets require an explicit task setting, never automatic expansion.
Preserve scientific validation and source/structure identities.

## Placement methods

Linux defaults to `scripts/lightweight_adsorption_enumerator.py`: bounded
geometric top/bridge/threefold initial candidates. This mode is already authorized;
do not ask again. It is not weighted-alpha, P0/P1/P2, clearance-optimized or
regular-topology evidence. Recipes explicitly requiring those quantities cannot
use geometric candidates as substitutes.

The separate Windows MJS engine implements weighted-alpha topology. AdsorbDiff
is optional when installed and recipe-authorized. Missing engines are dependency
failures, not permission to relabel another method. All routes require an
accepted clean-slab predecessor and downstream relaxation/diagnosis.

`ENVIRONMENT/build_tools/slabuilder` supplies bulk/slab generation, molecule
construction and structure checks only. Its former placement, weighted-alpha
dispatch and structure-proposal APIs are retired; use the dedicated routes above.

## Handoff

Metadata records recipe/procedure identity, source structure and source IDs,
site-aligned initial moments when present, composition, cell/surface/termination/
vacuum/site settings, charge/spin/constraints/PBC when applicable, exact generated
paths, validation and caveats. Distinct unresolved source candidates remain
distinct. Modeling does not optimize structures, choose a calculation backend,
update strategy queues or establish energies/claims from geometry alone.
