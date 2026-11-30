---
name: place-adsorbates-with-mjs-lightweight
description: Place bounded adsorbate candidates on an accepted clean slab using a recipe-specified method.
---

# Place bounded adsorbate candidates on an accepted clean slab using a recipe-specified method

Read the root workflow and `SKILL/modeling/workflow.md` when present.
Default on Linux is geometric top/bridge/threefold enumeration with scripts/lightweight_adsorption_enumerator.py. Use a small chemically diverse candidate set and explicit input structure metadata. Weighted-alpha topology is a distinct Windows method; AdsorbDiff is optional when installed and recipe-authorized. Never label geometric candidates as weighted-alpha evidence. All routes require an accepted relaxed clean slab and record exact source structure and placement settings.

Choose sites using existing papers or targeted web search before placement.
Default maximum: four candidates per slab/adsorbate, not four per site class.
Pass ranked choices with repeated `--site LABEL:KIND:ENSEMBLE` (for example
`--site alloy:bridge:Co-Re`). The script picks one representative per requested
choice; without choices it uses a bounded diverse geometric fallback, not a
literature-based ranking. `--max-candidates` defaults to 4; increase only when
the task explicitly requests more. No rationale, expansion or search report files.
Choices apply to all adsorbates in one invocation. For species-specific choices,
invoke separately with different `--adsorbates` and fresh output directories.
Never overwrite an earlier candidate set; use a new attempt directory.

## Execution tools

Weighted-alpha retains one site JSON and its staged POSCAR, not CSV/XYZ/HTML
mirrors. New/legacy engine flags remain distinct; both use one execution path.

- `SKILL/modeling/place-adsorbates-with-mjs-lightweight/scripts/lightweight_adsorption_enumerator.py`
- `SKILL/modeling/place-adsorbates-with-mjs/scripts/place_adsorbates_with_mjs.py`
- `SKILL/modeling/place-adsorbates-with-adsorbdiff/bin/patch_e3nn_torch_load.py`
- `SKILL/modeling/place-adsorbates-with-adsorbdiff/scripts/adsorbdiff_place_candidates.py`
- `SKILL/modeling/place-adsorbates-with-adsorbdiff/scripts/poscar_to_adsorbdiff_input.py`
- `SKILL/modeling/place-adsorbates-with-adsorbdiff/scripts/sample.py`
- `SKILL/modeling/place-adsorbates-with-adsorbdiff/scripts/adsorbate_checker.py`

This skill owns the former operations: `place-adsorbates-with-mjs`, `place-adsorbates-with-adsorbdiff`. Resolve old names through `SKILL/aliases.json`.

For AdsorbDiff: prepare POSCAR/tags, select the explicit adsorbate ID/SMILES,
and generate bounded candidates with `--lmdb-output`. Pass that dataset to
`sample.py --dataset DIR --checkpoint FILE --config FILE --output NEW_DIR`.
Use the complete recipe-authorized sampling YAML and a compatible checkpoint;
do not infer checkpoint architecture or scientific settings from filenames.
Sampling records settings and raw trajectories. Read each final frame with ASE
and pass candidate structures to the common UMA relaxation and diagnosis flow.
Do not rank unrelaxed diffusion samples by energy or use convergence-blind best
selection. GemNet post-relaxation and the old controller/workflow CLI are retired;
a recipe explicitly requiring GemNet needs scientific revision, not silent UMA substitution.

