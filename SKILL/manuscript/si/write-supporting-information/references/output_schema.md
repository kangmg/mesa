# Supporting Information output

One supporting_information_text.json contains schema_version, strategy_id,
source_manuscript_docx, extracted SI text, detected_si_captions, validation,
and section_bundle. Each available bundle entry supplies
target_placeholders.text and sections with render_title=false and paragraph
content_blocks. The section inserter consumes the bundle directly; no separate
section files are required. Validate before publication. Keep original source
precision; public non-integer text uses at most two decimal places. Empty
calculation details are omitted from the bundle and listed in missing_details;
their template placeholder must be resolved explicitly at finalization.
