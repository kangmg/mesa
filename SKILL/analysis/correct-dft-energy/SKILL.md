---
name: correct-dft-energy
description: Assemble supported OER or NO3RR free-energy corrections from explicit calculation evidence.
---

# Assemble supported OER or NO3RR free-energy corrections from explicit calculation evidence

Read the root workflow and `SKILL/analysis/workflow.md` when present.
Run scripts/run_correct_dft_energy.py with the requested chemistry and exact energy/vibration sources. Preserve units, reference states, stoichiometry, potential/pH conventions and correction provenance. The historical name does not authorize DFT execution. Do not mix MLIP and external DFT energies without a justified explicit comparison. Missing corrections remain missing, never silently zero.

## Execution tools

Each reaction engine retains one complete `oer_bookkeeping.json` or
`no3rr_bookkeeping.json`, including numerical tables, ranking, warnings and
reference provenance. Read those embedded tables directly downstream.
`--export-tables` optionally restores legacy summary JSON and CSV copies;
the dispatcher passes this flag through. Existing files are never cleaned up
automatically. `scripts/validate_skill.py` checks the merged engine layout;
missing optional example assets are reported, not treated as numerical passes.

- `SKILL/analysis/correct-dft-energy/scripts/run_correct_dft_energy.py`

This skill owns the former operations: `assemble-oer-energy-corrections`, `assemble-no3rr-energy-corrections`. Resolve old names through `SKILL/aliases.json`.
