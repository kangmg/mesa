---
name: insert-strategy-figures-into-docx
description: Insert realized PNG figures and existing public captions into DOCX with deterministic main/SI numbering.
---

Read `SKILL/manuscript/workflow.md`. Run
`scripts/insert_strategy_figures_docx.py --template FILE --caption-info FILE --output NEW.docx`.
Optional --realization supplies levels/fallback paths; --location-map overrides
placement. `--caption-info figure_bundle.json` reads captions and realization
from the single bundle without intermediate exports. Legacy caption JSON remains supported.
The location map controls
main/si/skip and order. Without it, supplementary becomes SI, archive/unnecessary
and blocked figures are skipped, and other realized figures are main text.

Number after ordering: Fig. 1… and Fig. S1…. Failed, excluded, skipped or
image-missing records receive no number. Replace the main FIGURE_NUMBER/title/
caption placeholder paragraph; SI blocks follow SI_SMALL_CONTENT_TEXT by default.

Use only public figure_title, caption and extended_caption fields, unchanged.
Format “Fig. N | Title. Caption.” with label/separator/title bold and body regular.
Do not expose internal IDs, provenance or blocker text in captions.

Fit images to both width and height while preserving aspect ratio (defaults
6.25×9 inches); inspect tall images. Preserve DOCX namespaces and existing parts.
Retain only the new DOCX; insertion details return on stdout. Optional report
JSON report paths must not collide with input or output. The duplicate --report-md
exporter is retired. No figure generation, scientific
selection, caption writing or skeleton overwrite.
