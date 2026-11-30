#!/usr/bin/env python3
"""Download search handoffs using stdlib only; resume verified PDFs in place."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
import sys
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from paper_catalog import records, SECTIONS
from urllib.parse import quote, urljoin, urlparse






class PDFLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name", "").lower() in ("citation_pdf_url", "wkhealth_pdf_url"):
            self.links.append(attrs.get("content", ""))
        elif tag in ("a", "link"):
            href = attrs.get("href", "")
            if ".pdf" in href.lower() or attrs.get("type") == "application/pdf":
                self.links.append(href)


def is_pdf(data):
    return data.lstrip().startswith(b"%PDF-") and b"%%EOF" in data[-4096:]


def atomic_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".download-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def candidates(item):
    urls = [item.get("pdf_url"), item.get("url"), *item.get("alternate_urls", [])]
    if item.get("arxiv_id"):
        identifier = str(item["arxiv_id"]).removeprefix("arXiv:")
        urls.insert(0, "https://arxiv.org/pdf/" + quote(identifier, safe="/"))
    if item.get("doi"):
        doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", str(item["doi"]), flags=re.I)
        urls.append("https://doi.org/" + quote(doi, safe="/"))
    return list(dict.fromkeys(url for url in urls if isinstance(url, str) and urlparse(url).scheme in ("http", "https")))


def paper_identity(item):
    raw = str(item.get("doi") or item.get("arxiv_id") or item.get("pdf_url") or item.get("url")).strip()
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", raw, flags=re.I).casefold() if item.get("doi") else raw


def download_one(item, outdir, timeout=30, max_bytes=50_000_000):
    identity = paper_identity(item)
    filename = hashlib.sha256(identity.encode()).hexdigest()[:20] + ".pdf"
    path = outdir / SECTIONS.get(item.get("section"), "domain_papers") / filename
    result = {"title": item["title"], "section": item.get("section"),
              "sections": item.get("sections", [item.get("section")]), "identifier": identity}
    # Reuse an old section's PDF in place instead of copying it into another role.
    originals = [identity, str(item.get("doi") or item.get("arxiv_id") or item.get("pdf_url") or item.get("url")),
                 *item.get("identifiers", [])]
    existing = [outdir / folder / (hashlib.sha256(raw.encode()).hexdigest()[:20] + ".pdf")
                for raw in dict.fromkeys(originals) for folder in SECTIONS.values()]
    path = next((p for p in existing if p.is_file() and is_pdf(p.read_bytes())), path)
    if path.exists():
        if is_pdf(path.read_bytes()):
            return dict(result, status="available", path=str(path.resolve()), reused=True)
        # Do not overwrite a corrupt pre-existing file without reporting it.
        return dict(result, status="unavailable", errors=["Existing destination is not a complete PDF: " + str(path)])
    queue = candidates(item)
    visited = set()
    errors = []
    while queue and len(visited) < 8:
        url = queue.pop(0)
        if url in visited or urlparse(url).scheme not in ("http", "https"):
            continue
        visited.add(url)
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "MESA-paper-downloader/1.0", "Accept": "application/pdf,text/html;q=0.9"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = response.read(max_bytes + 1)
                final_url = response.geturl()
            if len(data) > max_bytes:
                raise ValueError("Download exceeds size limit")
            if is_pdf(data):
                atomic_bytes(path, data)
                return dict(result, status="available", path=str(path.resolve()), source_url=final_url, reused=False,
                            sha256=hashlib.sha256(data).hexdigest())
            parser = PDFLinks()
            parser.feed(data.decode("utf-8", errors="replace"))
            queue.extend(urljoin(final_url, link) for link in parser.links if link)
            errors.append(url + ": no complete PDF returned")
        except (OSError, ValueError, urllib.error.URLError) as exc:
            errors.append(url + ": " + str(exc))
    return dict(result, status="unavailable", errors=errors or ["No downloadable URL or DOI"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args(argv)
    if args.workers < 1 or args.timeout <= 0:
        parser.error("workers and timeout must be positive")
    grouped = {}
    for item in records(json.loads(args.input.read_text())):
        identity = str(item.get("doi") or item.get("arxiv_id") or item.get("pdf_url") or item.get("url")).strip()
        key = paper_identity(item)
        paper = grouped.setdefault(key, dict(item, sections=[], alternate_urls=[], identifiers=[]))
        if identity not in paper["identifiers"]:
            paper["identifiers"].append(identity)
        if item["section"] not in paper["sections"]:
            paper["sections"].append(item["section"])
        for url in candidates(item):
            if url not in paper["alternate_urls"]:
                paper["alternate_urls"].append(url)
    papers = list(grouped.values())
    if not papers:
        parser.error("No paper records; expected sections with title and DOI/arxiv_id/pdf_url/url")
    args.outdir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=min(args.workers, 8)) as pool:
        results = list(pool.map(lambda item: download_one(item, args.outdir, args.timeout), papers))
    available = sum(item["status"] == "available" for item in results)
    report = {"schema_version": 1, "source": str(args.input.resolve()), "papers": results,
              "available": available, "unavailable": len(results) - available}
    output = args.outdir / "download_results.json"
    atomic_bytes(output, (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode())
    print(json.dumps({"result": str(output), "available": available, "unavailable": len(results) - available}))
    return 0 if available else 1


if __name__ == "__main__":
    raise SystemExit(main())
