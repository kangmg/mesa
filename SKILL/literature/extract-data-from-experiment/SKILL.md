---
name: extract-data-from-experiment
description: Extract experimental claims, computational strategies or background evidence from a local paper.
---

# Extract experimental claims, computational strategies or background evidence from a local paper

Read the root workflow and `SKILL/literature/workflow.md` when present.
Choose exactly one extraction role: experimental claim, computational proof strategy, or general insight. Use the corresponding engine below with its --help options. Pass the local PDF and save its structured response once. Preserve source identifiers, caveats and references. Do not extract unavailable PDFs or infer unreported measurements.

The three CLI paths share `SKILL/_shared/paper_extraction.py`; their scientific
prompts remain role-specific. Use `--save-response <paper_response.json>` for
one consumer-compatible API response JSON, without a duplicate text report.
Matching PDF bytes, filename, role, model and prompt reuse that response offline.
Changed inputs or legacy responses without a fingerprint require a new output
path; never delete an old result to force reuse. Legacy responses remain readable
by downstream consumers, but are not automatically certified for a new request.
`--dry-run` checks the PDF without an API call or output file.

Experimental extraction preserves the primary-claim/source-location validator.
Strategy and general-insight output must be one literal dictionary assignment
with the expected name and top-level fields; it is parsed, never executed.
These are format checks, not proof that extracted scientific claims are correct.
Failed/incomplete or invalid responses are not published. Dispatch at most one
worker per response path to avoid duplicate paid requests.

## Execution tools

- `SKILL/literature/extract-data-from-experiment/scripts/ask_pdf.py`
- `SKILL/literature/extract-strategy-paper/scripts/decompose_pdf.py`
- `SKILL/literature/extract-general-insights-paper/scripts/extract_general_insight.py`

This skill owns the former operations: `extract-strategy-paper`, `extract-general-insights-paper`. Resolve old names through `SKILL/aliases.json`.
