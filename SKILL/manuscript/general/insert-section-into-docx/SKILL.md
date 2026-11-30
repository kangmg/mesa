---
name: insert-section-into-docx
description: Insert validated section JSON or bundles into DOCX placeholders while preserving figures, citations and Word equations.
---

Read `SKILL/manuscript/workflow.md`. Run
`scripts/insert_section_docx.py --template FILE --section-json SECTIONS --output NEW.docx`.
Input contract: `references/section_json_schema.md`. A section_bundle is inserted
in memory and saved once. Each target must be unique and occur exactly once;
failed writer validation or a missing target must not publish a partial document.

Sections use ordered paragraph/equation content_blocks. Titles use small_title
or title unless render_title=false. Supported paragraph styling: bold, italic,
font_size_pt, align. Preserve prose and literal citation keys; do not insert
missing_details into the body or overwrite the template.

Equations require type=equation and latex, not raw TeX inside paragraphs.
Default OMML conversion uses Pandoc (PATH or DEPENDENCY/tools/pandoc/bin/pandoc)
only when equations exist. Plain-text mode requires explicit user request.
Aligned rows become separate Word equations, with blank spacing around the
logical group. Equation labels are not rendered.

Defaults target METHOD_TEXT and METHODS_SMALL_TITLE; other targets come from
the bundle or --placeholder. Preserve Word namespaces, canonical compatibility
prefixes and mc:Ignorable. With --distribute-figures, move existing main Fig. N
drawing/caption blocks after their first Results mention; never regenerate,
duplicate or move SI figures. Only final DOCX is retained; --report-json optionally
exports insertion details. The duplicate --report-md exporter is retired.
