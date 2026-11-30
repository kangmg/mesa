---
name: write-supporting-information
description: Build one inserter-ready Supporting Information bundle from existing manuscript details and SI figure captions.
---

Read `SKILL/manuscript/workflow.md`. Run
`scripts/write_supporting_information.py --manuscript-docx FILE --strategy-id S1`.
It reads existing SI captions and calculation-detail paragraphs; it does not run
calculations or invent parameters. Missing material stays visibly absent.

One supporting_information_text.json contains available SI sections as a
section_bundle. Missing calculation details are listed in missing_details, not
fabricated or passed as an empty section. Pass the bundle to insert-section-into-docx for one document
save. See `references/output_schema.md` for the contract. Failed validation
does not publish a bundle. No split JSON or duplicate Markdown is written.

For evidence-backed thermochemistry text, read
`references/gibbs_thermochemistry_example.md`. Use only evaluated terms,
in equation → definitions → gas/adsorbate/clean-slab order; label MLIP energy
E_UMA, never DFT. The legacy DFT placeholder name is not a method claim.
Retain existing citations and full source precision; public non-integer text
uses at most two decimals. Add no new findings or future-work prose.
Insertion is additive; use the manuscript polish pipeline's methods_to_si
operation only when existing main-text details should subsequently move.
