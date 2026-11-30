---
name: polish-manuscript-notation
description: Finalize DOCX notation, references, placeholders, equations and SI placement in one transaction.
---

# Finalize DOCX notation, references, placeholders, equations and SI placement in one transaction

Read the root workflow and `SKILL/manuscript/workflow.md` when present.
Use scripts/polish_manuscript.py --input-docx <input> --output-docx <final> --config <pipeline.json>. It reads one package, applies configured XML transforms in memory, validates each stage and atomically publishes one DOCX. No stage subprocesses, intermediate documents or configuration/report files are created. --report-json optionally saves one combined report. Preserve figure/equation/package integrity and do not rewrite scientific claims. Only move Methods detail already preserved in SI.

## Execution tools

The pipeline config is `{"stages": [{"operation": "notation", "config": {...}}]}`.
Each inline `config` follows its existing engine's schema. Supported operations
are `placeholders`, `references`, `si_references`, `methods_to_si`, `notation`,
and `equations`; list only needed stages in their intended order. Input and
output DOCX paths must differ. A failed stage leaves the previous output intact.
Standalone engines use the same transformations; reports are opt-in there too.

- `SKILL/manuscript/polish/polish-manuscript-notation/scripts/polish_notation.py`
- `SKILL/manuscript/polish/polish-manuscript-notation/scripts/polish_manuscript.py`
- `SKILL/manuscript/polish/resolve-manuscript-placeholders/scripts/polish_placeholders.py`
- `SKILL/manuscript/polish/polish-manuscript-references/scripts/polish_references.py`
- `SKILL/manuscript/polish/polish-si-references/scripts/polish_si_references.py`
- `SKILL/manuscript/polish/number-manuscript-equations/scripts/number_equations.py`
- `SKILL/manuscript/polish/move-methods-details-to-si/scripts/move_methods_details_to_si.py`

This skill owns the former operations: `resolve-manuscript-placeholders`, `polish-manuscript-references`, `polish-si-references`, `number-manuscript-equations`, `move-methods-details-to-si`. Resolve old names through `SKILL/aliases.json`.
