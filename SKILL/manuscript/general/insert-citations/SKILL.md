---
name: insert-citations
description: Render selected citations and bibliography into a final DOCX without changing citation decisions.
---

Read `SKILL/manuscript/workflow.md`. Run
`scripts/insert_citations.py --cited-section-json FILE --output-docx NEW.docx`.
Add --input-docx to preserve an assembled manuscript. Multiple cited-section
files are ordered as supplied; merge sources and assign first-appearance numbering.
Contract: `references/output_schema.md`.

Use only citation_sources_used. Preserve each placeholder's citation keys/order;
convert {{cite:Key1;Key2}} to Pandoc citations with local numeric CSL. No search,
LLM selection, Zotero fields or new citations. Human-check flags remain review
obligations even though the renderer renders their already-selected citations.

Pandoc is required (PATH or DEPENDENCY/tools/pandoc/bin/pandoc). Markdown,
BibTeX, CSL, sanitized reference DOCX and bibliography rendering are temporary.
In manuscript mode, update matched paragraphs and REFERENCES_TEXT (or stale
numeric entries immediately below References), not the whole manuscript through
Pandoc. Preserve equations, images, Word namespaces and mc:Ignorable.

Validate every DOCX XML part before publishing; preserve previous output on
failure. Retain only the final DOCX. Warnings/validation return on stdout;
--report-json optionally saves them. Never overwrite the input manuscript.
