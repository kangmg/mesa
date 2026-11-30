#!/usr/bin/env python3
"""Create independent SI references in a DOCX from config."""

from __future__ import annotations

import sys as _mesa_sys
from pathlib import Path as _MesaPath
_mesa_sys.path.insert(0, str(next(p for p in _MesaPath(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from mesa_io import compact_text_1 as compact_text, restore_namespaces_1 as restore_namespaces

from docx_transaction import run_stage, parse_args
from word_xml import NS, qn
from manuscript_text import paragraph_text as combined_text
import re
from copy import deepcopy
from typing import Any
from xml.etree import ElementTree as ET


XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def paragraph_ppr(p: ET.Element | None) -> ET.Element | None:
    if p is None:
        return None
    ppr = p.find("./w:pPr", NS)
    return deepcopy(ppr) if ppr is not None else None


def first_run_rpr(p: ET.Element | None) -> ET.Element | None:
    if p is None:
        return None
    run = p.find("./w:r", NS)
    if run is None:
        return None
    rpr = run.find("./w:rPr", NS)
    return deepcopy(rpr) if rpr is not None else None


def make_paragraph(text: str, ppr: ET.Element | None = None, rpr: ET.Element | None = None) -> ET.Element:
    p = ET.Element(qn("w", "p"))
    if ppr is not None:
        p.append(deepcopy(ppr))
    r = ET.SubElement(p, qn("w", "r"))
    if rpr is not None:
        r.append(deepcopy(rpr))
    t = ET.SubElement(r, qn("w", "t"))
    if text.startswith(" ") or text.endswith(" "):
        t.set(XML_SPACE, "preserve")
    t.text = text
    return p


def replace_paragraph(body: ET.Element, child: ET.Element, text: str) -> None:
    children = list(body)
    idx = children.index(child)
    new_p = make_paragraph(text, paragraph_ppr(child), first_run_rpr(child))
    body.remove(child)
    body.insert(idx, new_p)


def polish_si(body: ET.Element, config: dict[str, Any]) -> dict[str, Any]:
    start_heading = str(config.get("si_citation_start_heading") or "")
    citation_map = {str(k): str(v) for k, v in config.get("citation_map", {}).items()}
    refs = {str(k): str(v) for k, v in config.get("references", {}).items()}
    refs_heading = str(config.get("references_heading") or "References")
    children = list(body)
    start_idx = None
    for idx, child in enumerate(children):
        if child.tag == qn("w", "p") and compact_text(combined_text(child)) == start_heading:
            start_idx = idx
            break
    if start_idx is None:
        raise ValueError(f"SI citation start heading not found: {start_heading}")
    replacement_counts = {new: 0 for new in citation_map.values()}
    scan_end = len(children)
    for idx in range(start_idx + 1, len(children)):
        child = children[idx]
        if child.tag != qn("w", "p"):
            continue
        text = compact_text(combined_text(child))
        if text == refs_heading or re.match(r"^\[S\d+\]", text):
            scan_end = idx
            break
        updated = text
        for old, new in citation_map.items():
            if old in updated:
                replacement_counts[new] += updated.count(old)
                updated = updated.replace(old, new)
        if updated != text:
            replace_paragraph(body, child, updated)
    children = list(body)
    insert_at = scan_end
    if insert_at < len(children) and compact_text(combined_text(children[insert_at])) == refs_heading:
        remove_at = insert_at
        while remove_at < len(children):
            child = children[remove_at]
            if child.tag == qn("w", "p"):
                text = compact_text(combined_text(child))
                if remove_at == insert_at or re.match(r"^\[S\d+\]", text):
                    body.remove(child)
                    remove_at += 1
                    continue
            break
    children = list(body)
    insert_at = min(insert_at, len(children))
    heading_ppr = paragraph_ppr(children[start_idx])
    body_ppr = paragraph_ppr(children[start_idx + 1]) if start_idx + 1 < len(children) else None
    body.insert(insert_at, make_paragraph(refs_heading, heading_ppr))
    inserted = [refs_heading]
    offset = 1
    for key in sorted(refs, key=lambda x: int(re.sub(r"\D", "", x) or 0)):
        text = f"[{key}] {refs[key]}"
        body.insert(insert_at + offset, make_paragraph(text, body_ppr))
        inserted.append(text)
        offset += 1
    return {"citation_replacements": replacement_counts, "inserted_references": inserted}


def transform(original_xml, config):
    root = ET.fromstring(original_xml)
    body = root.find(".//w:body", NS)
    if body is None:
        raise ValueError("DOCX body not found.")
    result = polish_si(body, config)
    serialized = restore_namespaces(ET.tostring(root, encoding="utf-8", xml_declaration=True), original_xml)
    check = ET.fromstring(serialized)
    text = "\n".join(compact_text(combined_text(p)) for p in check.findall(".//w:body/w:p", NS))
    missing = [label for label in config.get("references", {}) if f"[{label}]" not in text]
    report = {
        "schema_version": 1,
        **result,
        "validation": {"ok": not missing, "missing_si_reference_labels": missing},
        "warnings": [] if not missing else [f"Missing SI reference labels: {', '.join(missing)}"],
    }
    return serialized, report


def run(args):
    return run_stage(args, transform)


if __name__ == "__main__":
    result = run(parse_args())
    raise SystemExit(0 if result["validation"]["ok"] else 2)
