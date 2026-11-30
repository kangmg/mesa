---
name: paper-downloader
description: Automatically download research PDFs from a paper search handoff, DOI, arXiv identifier, or PDF URL and resume existing downloads.
---

# Paper Downloader

Read the literature workflow. Use the stdlib-only batch entry point:

```bash
python3 SKILL/literature/paper-downloader/scripts/download_papers.py \
  --input project/<name>/literature/search/paper_search_results.json \
  --outdir project/<name>/literature
```

Input is `{"sections":{"domain_foundation":[],"computational_proof_strategy":[],
"legacy_anchor":[]}}`. Each paper has `title` and at least one of `doi`,
`arxiv_id`, `pdf_url`, or `url`. Flat `papers` lists with a `section`
field are also accepted. For a single requested paper, use that same format.

The downloader tries supplied PDF/landing URLs, arXiv, DOI redirects, and
publisher PDF metadata. It validates PDF bytes, bounds concurrency/size/time,
reuses existing PDFs, and writes PDFs plus one `download_results.json`.
Each paper downloads once across sections; `sections` retains all memberships.
Existing PDFs in another section are referenced in place, never copied.
HTML access-denial pages are never saved as PDFs.

Pass available paths directly to extraction; do not ask for manual downloads
or create a manual queue. For unavailable items, use metadata tools to find an
alternate repository/preprint URL and retry only those items. Do not bypass
authentication or fabricate paper content. Continue available papers and ask
for help only when unavailable evidence blocks the actual task.

The duplicate legacy resolver is retired. The stdlib downloader needs no
paper_search or curl_cffi installation.
