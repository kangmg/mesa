---
name: plot-energy-diagram
description: Plot validated reaction-energy profiles or descriptor/activity volcano comparisons.
---

# Plot validated reaction-energy profiles or descriptor/activity volcano comparisons

Read the root workflow and `SKILL/figure/workflow.md` when present.
Choose the energy-diagram or volcano engine below. Require labeled units, reference conventions and source tables. Do not invent missing values or imply measured activity from a descriptor proxy. Keep one requested figure export plus the numerical source already used; extra formats are opt-in.

## Execution tools

- `SKILL/figure/plot-energy-diagram/scripts/plot_energy_diagram.py`
- `SKILL/figure/plot-sabatier-volcano/scripts/plot_volcano.py`

This skill owns the former operations: `plot-sabatier-volcano`. Resolve old names through `SKILL/aliases.json`.
