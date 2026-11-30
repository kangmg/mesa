---
name: write-title-abstract-keywords-conclusion
description: Draft title, abstract, keywords and conclusion from an assembled manuscript without adding new claims.
---

Read `SKILL/manuscript/workflow.md`. Run
`scripts/write_abstract_keywords_conclusion.py --manuscript-docx FILE --strategy-id S1`
after the body, Methods and captions exist. It extracts DOCX context and writes
one title_abstract_keywords_conclusion_text.json with section_bundle; insert
the bundle in one pass using insert-section-into-docx.
`references/output_schema.md` defines its contract.

Use only manuscript-supported facts. No citations, figure references, internal
workflow language, paths or unsupported electronic/kinetic/solvation claims.
Do not add standalone missing-evidence, limitations or future-work paragraphs;
keep conclusions bounded by the evidence. Public non-integer values use at
most two decimals; source context retains full precision.

Title: one line, no final period. Abstract: one paragraph. Keywords: 5–8 short
phrases. Conclusion: 2–3 paragraphs. No DOCX editing or citation selection here.
Normal drafting uses OPENAI_API_KEY; `--no-llm` is a smoke test, not research prose.
Debug files and split sections require explicit export flags; Markdown copies are retired.
