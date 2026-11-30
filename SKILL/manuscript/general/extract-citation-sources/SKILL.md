---
name: extract-citation-sources
description: Build a bounded citation library from local PDFs, their printed references and reviewed method references.
---

Read `SKILL/manuscript/workflow.md`. Run
`scripts/extract_citation_sources.py --project project/NAME`.
Defaults read literature/ plus legacy strategy_generation/papers and experimental_data; override with
repeatable --pdf-root. Retain one references/citation_sources.json;
--export-bib is optional. Contract: `references/citation_source_schema.md`.
Accept `paper_search_results.json` directly with `--search-report`; the default
lookup prefers it over legacy search Markdown. Download and citation consumers
share the same paper-record reader. Exact PDF/search/registry/parser fingerprints
reuse the existing library without repeated PDF extraction; `--refresh` rebuilds.
No extra cache file or text mirror is written.

Include local primary papers, explicit second-neighbor bibliography entries,
numbered citation contexts and the reviewed canonical method registry. A search
report may enrich metadata only for a matched local PDF. No additive search,
DOI lookup, source recommendation or sentence-level citation selection here.

Keep raw reference strings and uncertainty warnings. Never invent bibliographic
fields. Use raw text order for body citation contexts and layout text for
references; split multi-column references on numbered markers. Canonical method
references come only from the bundled or explicitly supplied reviewed registry.
