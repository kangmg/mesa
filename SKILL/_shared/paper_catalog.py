"""Canonical search-paper records shared by download and citation consumers."""
SECTIONS = {
    "domain_foundation": "domain_papers",
    "computational_proof_strategy": "strategy_papers",
    "legacy_anchor": "legacy_papers",
}


def records(payload):
    """Accept the canonical sections object, flat papers, and old section lists."""
    result = []
    seen = set()

    def visit(value, section="domain_foundation"):
        if isinstance(value, list):
            for item in value:
                visit(item, section)
        elif isinstance(value, dict):
            section = value.get("section", section)
            if value.get("title") and any(value.get(k) for k in ("doi", "arxiv_id", "pdf_url", "url")):
                item = dict(value, section=section)
                identity = str(item.get("doi") or item.get("arxiv_id") or item.get("pdf_url") or item.get("url")).strip()
                key = (section, identity.casefold() if item.get("doi") else identity)
                if key not in seen:
                    seen.add(key)
                    result.append(item)
                return
            for key, child in value.items():
                if key in SECTIONS:
                    visit(child, key)
                elif key in ("sections", "papers", "results", "items"):
                    visit(child, section)

    visit(payload)
    return result
