---
name: evaluate-energy-diagram
description: Evaluate reaction-energy tables from CSV or dictionary input with explicit references and evidence boundaries.
---

# Evaluate reaction-energy tables from CSV or dictionary input with explicit references and evidence boundaries

Evaluate supplied reaction-coordinate energies. Preserve balanced stoichiometry,
units, reference states, and correction provenance. Use a consistent energy
convention across the input table. Report rankings as thermodynamic results.

## Execution tools

Evaluation returns structured numerical evidence without a duplicate Markdown
report by default. Set `include_markdown_report: true` to include readable text,
or `report_path` to request a file. Unresolved-ranking plot handoffs target the
volcano operation of `plot-energy-diagram`; a plot does not resolve missing
scientific evidence or turn thermodynamic ranking into kinetics.

From this skill directory, pass an input JSON with `csv_path`, `csv_text`,
or dictionary energy data:

```bash
python MYSKILL/reaction_energy_evaluation.py --input energies.json --output evaluation.json
```

Supply experimental context as optional structured input. Compare numerical
results only when quantities, units, conditions and evidence are compatible.

The legacy name `construct-energy-diagram` resolves to this evaluator through
`SKILL/aliases.json`.
