---
name: write-introduction-section
description: Collect literature evidence and draft a supported Introduction.
---

# Collect literature evidence and draft a supported Introduction

Read the root workflow and `SKILL/manuscript/workflow.md` when present.
Collect the citation library and extracted literature into introduction_writer_digest.json, then call scripts/write_introduction_section.py. The Introduction is literature-led; use selected strategy only for the final objective. Do not insert result values, figures or uncomputed mechanisms. Save the evidence digest and section JSON; citation selection remains a separate evidence check.

## Execution tools

The collector retains `introduction_writer_digest.json` with source paths,
citation seeds and evidence availability. `--debug` adds diagnostic evidence
JSON; Markdown copies are retired.

- `SKILL/manuscript/intro/write-introduction-section/scripts/write_introduction_section.py`
- `SKILL/manuscript/intro/collect-introduction-evidence/scripts/collect_introduction_evidence.py`

This skill owns the former operations: `collect-introduction-evidence`. Resolve old names through `SKILL/aliases.json`.
