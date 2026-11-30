---
name: evaluate-energy-diagram
description: Construct and evaluate reaction-energy profiles with explicit references and evidence boundaries.
---

# Construct and evaluate reaction-energy profiles with explicit references and evidence boundaries

Use the construction engine only when its data model matches the reaction; evaluate supplied energy tables with the evaluator. Preserve balanced stoichiometry, units, reference states, and correction provenance. Reject incompatible conventions. Electronic-energy and free-energy profiles are different quantities. Thermodynamic ranking does not establish kinetics.

## Execution tools

Evaluation returns structured numerical evidence without a duplicate Markdown
report by default. Set `include_markdown_report: true` to include readable text,
or `report_path` to request a file. Unresolved-ranking plot handoffs target the
volcano operation of `plot-energy-diagram`; a plot does not resolve missing
scientific evidence or turn thermodynamic ranking into kinetics.

- `SKILL/analysis/evaluate-energy-diagram/MYSKILL/reaction_energy_evaluation.py`

Supply experimental context as optional structured input. Compare numerical
results only when quantities, units, conditions and evidence are compatible.

This skill owns the former operations: `construct-energy-diagram`. Resolve old names through `SKILL/aliases.json`.
