---
name: select-citations
description: Select bounded sentence-level citations without changing manuscript prose or searching outside the local library.
---

Read `SKILL/manuscript/workflow.md`. Run
`scripts/select_citations.py --section-json FILE --citation-sources LIBRARY`.
Contract: `references/output_schema.md`. Retain one cited_section_text.json
with annotations, selected-source metadata and full citation_selection decisions.
Prompt/response exports are explicit options.

Preserve original paragraph text and equation blocks; add citation_annotations
and text_with_citation_placeholders. Select only keys in each sentence's packet.
Bound retrieval for ordinary primary/second-neighbor literature; supply all
backend-compatible canonical method records with full metadata and guidance,
without lexical ranking scores. Cite actual method use, not word overlap.

Honor section/backend-policy metadata. UMA-only passages cannot acquire VASP/DFT
method citations; flag stale electronic-method text for correction. Without LLM
selection, leave canonical Methods citations unselected for review.
--no-llm is retrieval-only fallback, not authoritative method selection.

Prefer primary sources for material/background claims and second-neighbor sources
for established methods/formalisms, never for newly computed project results.
Own figures, calculation counts, convergence and negative scope statements need
no literature citation unless a supplied source directly supports a convention
or explicit comparison. If support is unclear, select nothing and retain the
uncertainty. No prose rewriting, downloads, DOCX editing or new literature search.
