---
name: delegate-literature-workflow
description: Coordinate initial or post-strategy literature search, automatic download and extraction with fresh parallel workers.
---

# Prepare literature through claim-centered search, automatic download and extraction

Read the root workflow and `SKILL/literature/workflow.md` when present.
Preserve the exact author_reported_claim before dispatching claim-dependent work.
Maximize useful parallelism within available agent slots and API/resource limits.
Give workers task-local paths, assigned search sections or paper/role batches,
and exclusive output paths; never inherit the full conversation or spawn nested workers.
Use fresh workers for search and extraction batches. Retire finished workers;
do not turn the first search workers into a persistent pool for later stages.

For post-strategy refresh, follow the bounded mode in `SKILL/literature/workflow.md`:
use the completed outcome and key results, 1–2 questions and at most three new
papers. The initial three-section sweep below is not required in this mode.
Reuse existing evidence, include counterevidence, and return extraction paths
directly to strategy revision. No new useful papers must not block continuation.

- Search domain_foundation, computational_proof_strategy and legacy_anchor
  independently with paper_search MCP. Workers return compact metadata in the
  conversation; only the parent merges and deduplicates paper_search_results.json
  with title, identifiers, pdf_url, source, relevance and caveats. Keep supporting
  and challenging evidence and all applicable section memberships.
- Download the deduplicated set automatically with paper-downloader. Its bounded
  concurrent downloader writes the single download_results.json; never run
  competing writers against the same catalog or PDF destination.
- Assign available PDFs to concurrent extraction workers by unique PDF/role.
  Reuse matching validated results. A paper becoming available can proceed
  without waiting for unrelated downloads or extractions only when the downloader
  confirms completed, validated publication; file existence alone is insufficient.
  If the downloader reports only a final catalog, wait for that catalog before
  extraction dispatch. Refill free slots as validated inputs become available.
- Parent validates returned paths and source identities, then passes exact
  extraction paths downstream. One failure does not cancel independent work;
  required missing evidence remains explicit. No manual queue, worker report,
  duplicate search file, or extra paid LLM call for deterministic merging.

Use sequential execution only when dependencies or available resources require
it, or delegation is unavailable. Do not split trivial bookkeeping into agents.

## Initial search criteria

Use the exact claim plus a neutral material/reaction filter and section-role
terms; do not import an assumed phase, site or mechanism from other extraction
fields. Preserve association versus causation and the original proof target.

- `domain_foundation`: prefer reviews, perspectives and broad surveys that
  establish the material/reaction context, vocabulary and competing explanations.
- `computational_proof_strategy`: require an explicit computational signal in
  metadata/abstract. Mark `strategy_relation` as `direct_support`,
  `direct_challenge`, `computational_analogue` or `method_anchor`; state transfer
  limits in existing caveats. Seek distinct reusable tests, not just matching metals.
- `legacy_anchor`: seek foundational mechanisms, descriptors, benchmarks or
  methods. Leave empty if none is useful; cross-listing alone is not coverage.

Search these roles separately across suitable Crossref, Semantic Scholar,
OpenAlex or arXiv sources, initially requesting 5–10 candidates per source/query.
Use available paper_search MCP or its configured metadata CLI; if unavailable,
use web search with the same criteria. Broaden an undercovered role with another
focused query; do not retry indefinitely or fill quotas with weak matches.
Deduplicate without losing section roles or distinct scientific approaches.
The post-strategy three-paper cap does not apply to initial preparation; select
for useful coverage rather than an arbitrary small total. Keep classifications
and caveats in the existing catalog, with no extra ledger, report or approval gate.

## Execution tools

- `SKILL/literature/search-papers-with-mcp/scripts/project_author_claim.py`

This skill owns the former operations: `search-papers-with-mcp`. Resolve old names through `SKILL/aliases.json`.
