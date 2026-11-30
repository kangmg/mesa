---
name: write-results-section
description: Collect accepted results, assemble compatible literature comparisons and draft Results.
---

# Collect accepted results, assemble compatible literature comparisons and draft Results

Read the root workflow and `SKILL/manuscript/workflow.md` when present.
Collect exact accepted/caveated results and figure evidence into results_writer_digest.json. If quantitative literature comparisons are requested, run assemble_quantitative_comparisons.py and use its enriched digest. Arithmetic is permitted only for directly compatible quantities; contextual comparisons remain labeled. Pass the digest to scripts/write_results_section.py. Cover supplied main figures and text-only evidence without inventing unavailable data.

## Execution tools

Collectors retain only the writer digest by default; `--debug` adds diagnostic
evidence JSON. Figure input prefers `figure_bundle.json`; legacy mapping,
realization and caption files are read only when no bundle exists. Shared input
files are loaded once per collection.
Markdown copies are retired. Results lookup prefers `<id>_explicit_recipe`, falling
back to legacy `<id>_execution` only when needed.
For quantitative comparisons, read
`../assemble-quantitative-literature-comparisons/references/input_schema.md`.
Pass `--results-digest <results_writer_digest.json>` to the assembler and give
`results_writer_digest_with_comparisons.json` directly to the writer. The other
default output, `comparison_matrix.json`, preserves exclusions and acquisition
audit; it is not prose evidence. Reused literature requires source keys and
locators, not a fabricated new search or unrelated experimental alignment.

- `SKILL/manuscript/results/write-results-section/scripts/write_results_section.py`
- `SKILL/manuscript/results/collect-results-evidence/scripts/collect_results_evidence.py`
- `SKILL/manuscript/results/assemble-quantitative-literature-comparisons/scripts/assemble_quantitative_comparisons.py`

This skill owns the former operations: `collect-results-evidence`, `assemble-quantitative-literature-comparisons`. Resolve old names through `SKILL/aliases.json`.
