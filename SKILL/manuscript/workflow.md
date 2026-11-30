# Manuscript workflow

Manuscripts are requested deliverables, never a gate for strategy iteration.
Read the root contract. Use accepted project evidence, the writing profile when
present, and local citation sources; do not run calculations during writing.
Keep accepted, caveated, failed, excluded and missing evidence distinct.
An assembled manuscript is not itself scientific approval.

## Evidence and drafting

- `write-methods-sections` owns collection and drafting. Collect from the
  selected strategy's explicit recipe root, then pass `methods_writer_digest.json`
  to the writer. Preserve the four-section contract and explicit reference
  policy. UMA/MLIP evidence must not acquire stale VASP, PBE, PAW, k-point or
  plane-wave settings. Include equations only when supported by the digest.
- `write-introduction-section` owns literature-led collection and drafting.
  Use local paper extractions and the citation library. Follow the project's
  narrative order; reserve strategy context for the present-work objective.
  Do not introduce Results values, figures or execution counts.
- `write-results-section` owns result collection, optional quantitative
  comparison, and drafting. Use source tables, figure evidence and explicit
  coverage gaps. Quantitative comparisons require compatible reaction,
  conditions, reference state, units and normalization. Only direct pairs
  support differences, ratios or directional conclusions; contextual pairs
  require caveats, and incompatible pairs are excluded from writer evidence.
  Cover supplied main figures and text-only evidence without inventing plots.
- `write-title-abstract-keywords-conclusion` uses assembled manuscript context.
  Do not introduce new claims, analyses or citations.
- `write-supporting-information` uses existing SI figures and calculation
  details. Do not invent parameters or supplementary content.
  It emits one bundle of available sections for one-pass DOCX insertion, not split files.

Methods and Introduction can proceed independently once their evidence exists.
Results waits only for the evidence it actually uses. Missing optional figures
do not block unrelated sections. No forced experimental-supportive conclusion:
state the actual strength and limitations of the computed evidence.

Writers emit consumer JSON only; duplicate Markdown exporters are retired.
Prompt/raw-response diagnostics require `--debug`. Retain full numerical precision in
evidence; public non-integer prose and captions use at most two decimal places.
Do not expose workflow IDs, paths, JSON, skill names or planning language in
public prose. Do not imply electronic, kinetic or experimental evidence from
MLIP results that cannot supply it.

Introduction, Results and Methods share `SKILL/_shared/section_writer.py` for
execution and output handling. manuscript_text.py shares DOCX context extraction
and paragraph plumbing; prompts and scientific validators remain section-specific.
Context paths are null unless debug context
was actually saved; deterministic output remains a smoke-test mode, not evidence.
Identical model/prompt requests reuse a previously validated section JSON after
rerunning current validation. Changed requests or invalid results require a new
call. `--refresh` explicitly regenerates; no additional cache file is created.

## Figures and document assembly

`realize-strategy-figures` owns mapping, realization and captions.
`prepare_figures.py` is the composed entry point: one `figure_bundle.json` carries
all three stages to Results collection and DOCX insertion. Exact-request intent
reuse still remaps current evidence. Existing image exports are referenced in place.
Reuse explicit recipe roles and actual numerical/structural data. Record an evidence reason
for missing required figures; never manufacture data or proxy evidence.
`insert-strategy-figures-into-docx` inserts PNG exports, numbering main figures
as Fig. 1, etc., and SI figures as Fig. S1, etc. Check horizontal/vertical fit.

Use `insert-section-into-docx` for structured sections. Displayed equations must
be equation blocks with LaTeX input converted to Word OMML, not visible raw TeX.
Preserve figures, styling and package parts. Use `--distribute-figures` when
inserting Results into a document already containing figure blocks.

## Citations

`extract-citation-sources` builds a controlled library from project PDFs,
their explicit references and reviewed backend-compatible method candidates.
No new web references during insertion unless requested. `select-citations`
uses only known keys, preserves paragraph text, and may select no citation.
Match actual use of a method, never generic words or forced method citations.
If LLM method selection is unavailable, leave it uncited for review.
Use original experimental sources for their reported claims and strategy
sources for hypothesis/rationale claims. Do not cite own figures as literature.

`insert-citations` merges section citation layers in manuscript order, includes
only selected references and preserves the existing skeleton and figures.
Selection and insertion remain separate operations, not repeated approvals.
The source library consumes the same search JSON as downloading and reuses exact
PDF/search/registry/parser matches; it never requires a Markdown search mirror.
The source library and citation selection each retain one JSON; selection embeds
its complete decision audit. Figure captions are deterministic unless `--polish`
is requested. Figure mapping/realization/captioning retain JSON and actual exports,
not source copies or Markdown reports. Figure and citation insertion retain only
the final DOCX by default; optional reports are explicit exports.

## Finalization and retained files

Use `polish-manuscript-notation/scripts/polish_manuscript.py` with one ordered
pipeline config. Available operations: placeholders, references, si_references,
methods_to_si, notation, equations. Configure only needed operations. Preserve
scientific claims, independent SI numbering and Word equations; move only
existing Methods detail into SI. Validate each stage before publication.

The pipeline reads one package and transforms XML in memory, retaining one final
DOCX with atomic publication. There are no per-stage subprocesses or intermediate
documents/configs/reports. Standalone stages share the same implementation.
A combined report is opt-in.
Preserve the input document and existing historical files. ZIP/XML validation
is required; visual inspection or headless rendering is useful when available,
and its absence must not be reported as a visual pass.

Save deliverables under `project/<name>/manuscript/<strategy_id>/`. Keep source
evidence, citation library, consumer JSON, requested figure exports, the reusable
configuration and final DOCX. Do not create per-stage DOCX copies, Markdown
duplicates, empty ledgers or obligatory QA reports. Legacy engines that still
emit extra files remain compatibility paths until their consumers migrate.

Feed results, caveats and unresolved coverage directly to `generate-strategies`
when continuing research. Neither a manuscript nor a duplicate feedback report
is required before choosing the next strategy. Former skill names resolve via
`SKILL/aliases.json`; their scripts are implementation modules, not extra skills.
