# Literature workflow

Prepare traceable literature evidence with automatic download and extraction.
Use delegate-literature-workflow for a multi-step preparation task; a standalone
search, download, or extraction request may use the narrow skill directly.
The parent fills available worker slots with independent search sections or
unique paper/role batches and refills them as work finishes. Establish the
exact claim before dependent searches. Parent alone merges the search catalog;
one downloader owns its result catalog and each PDF has one writer. Workers
own disjoint extraction paths and do not delegate further. Apply API/resource
limits and continue sequentially when parallel work is unavailable.
Use fresh task-local workers across stages; finished search workers do not
become the extraction or strategy-execution team.

1. Extract the experimental claim with extract-data-from-experiment when a PDF
   defines the target. Preserve its exact author_reported_claim.
2. Search with search-papers-with-mcp, preserving supporting and challenging
   evidence and the domain / computational strategy / legacy sections.
3. Pass paper_search_results.json directly to paper-downloader. Download
   automatically; no manual queue, user confirmation, or phase boundary.
4. Use extract-data-from-experiment's strategy or general-insight operation for
   downloaded PDFs. Save one response JSON per paper/role. Matching fingerprinted
   results are reused without another API call; preserve legacy outputs without
   assuming they match changed inputs.
5. Return exact extraction paths to strategy generation or revision.

## After a completed strategy

After outcome classification and before queue revision, run one result-led
refresh through delegate-literature-workflow. Use the outcome and its key result
paths to ask 1–2 focused questions; do not repeat the initial broad survey.
Default to at most three new papers total, covering relevant support and
counterevidence. Reuse PDFs/extractions by identity and exact input fingerprint.
Use fresh task-local workers for this stage, with independent questions or paper
batches in parallel; do not resume the original literature workers.
Automatically download and extract accessible new papers. Merge new entries into
the existing search/download catalogs, preserving previous entries and paths;
keep only new PDFs and required extraction JSON, no refresh report or ledger.
Return extraction paths for `--supporting-artifact` in strategy revision.
If search yields nothing useful, access fails, or the search service is unavailable,
continue revision with existing evidence and a brief conversation note. Never
fabricate extracted content. Do not repeat a refresh already used by an existing
queue revision for the same outcome. New literature informs interpretation and
next work, never overwrites completed numerical results, diagnoses or outcomes.

For requested manuscript citations, pass the same search JSON and local PDFs to
extract-citation-sources. Exact source fingerprints reuse its existing library;
do not repeat search/extraction or create a Markdown handoff for this transition.

Search metadata is discovery evidence, not full-paper evidence. Never extract
a paper that was not retrieved. Record inaccessible papers in the downloader's
single result JSON, continue with available sources, and request user input
only when unavailable evidence actually prevents the requested research.

Save PDFs, search results, and extraction JSON under the project's literature
directory. No separate claim-ledger file, Markdown duplicate, download queue,
delegation report, or skill-call log is required. Legacy artifacts remain
readable and must not be deleted on resume.
