---
name: write-methods-sections
description: Collect MLIP method evidence and write the Methods section.
---

# Collect MLIP method evidence and write the Methods section

Read the root workflow and `SKILL/manuscript/workflow.md` when present.
Collect from the exact recipe execution root with collect_methods_evidence.py, then pass methods_writer_digest.json to scripts/write_methods_sections.py. Save the digest and consumer section JSON; prompt dumps are opt-in and Markdown copies are retired. Keep the fixed model/relaxation/vibration/electrochemical sections. Do not invent settings; omit unsupported method claims. Preserve backend_policy for citation validation.

## Execution tools

Collection reads UMA result JSON settings directly; no batch summary is required.
Actual execution settings override plans for the same sources. Failed/unreviewed
attempts remain distinct from scientifically accepted evidence.

- `SKILL/manuscript/methods/write-methods-sections/scripts/write_methods_sections.py`
- `SKILL/manuscript/methods/collect-methods-evidence/scripts/collect_methods_evidence.py`

This skill owns the former operations: `collect-methods-evidence`. Resolve old names through `SKILL/aliases.json`.
