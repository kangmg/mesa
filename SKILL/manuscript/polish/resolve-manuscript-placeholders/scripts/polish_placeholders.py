#!/usr/bin/env python3
"""Remove or replace unresolved manuscript placeholders in a DOCX."""

from __future__ import annotations

import sys as _mesa_sys
from pathlib import Path as _MesaPath
_mesa_sys.path.insert(0, str(next(p for p in _MesaPath(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from mesa_io import compact_text_1 as compact_text

from docx_transaction import run_stage, parse_args
from word_xml import NS, qn
from manuscript_text import paragraph_text as combined_text
from mesa_io import restore_namespaces_1 as restore_namespaces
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


def make_paragraph(text: str, ppr: ET.Element | None = None) -> ET.Element:
    p = ET.Element(qn("w", "p"))
    if ppr is not None:
        p.append(deepcopy(ppr))
    r = ET.SubElement(p, qn("w", "r"))
    t = ET.SubElement(r, qn("w", "t"))
    if text.startswith(" ") or text.endswith(" "):
        t.set(XML_SPACE, "preserve")
    t.text = text
    return p


def apply_policies(body: ET.Element, policies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    for policy in policies:
        placeholder = str(policy.get("placeholder") or "")
        action = str(policy.get("action") or "")
        heading = compact_text(policy.get("heading") or "")
        replacement = str(policy.get("replacement_text") or "")
        parent_map = {child: parent for parent in body.iter() for child in parent}
        for child in list(body.iter(qn("w", "p"))):
            text = compact_text(combined_text(child))
            if placeholder not in text:
                continue
            parent = parent_map.get(child)
            if parent is None:
                continue
            children = list(parent)
            idx = children.index(child)
            if action == "remove_placeholder_paragraph":
                parent.remove(child)
                actions.append({"placeholder": placeholder, "action": action, "removed": [text]})
            elif action == "remove_heading_and_placeholder":
                removed = [text]
                if idx > 0 and heading and compact_text(combined_text(children[idx - 1])) == heading:
                    parent.remove(children[idx - 1])
                    removed.insert(0, heading)
                parent.remove(child)
                actions.append({"placeholder": placeholder, "action": action, "removed": removed})
            elif action == "replace_with_text":
                new_p = make_paragraph(replacement, paragraph_ppr(child))
                parent.remove(child)
                parent.insert(idx, new_p)
                actions.append({"placeholder": placeholder, "action": action, "replacement_text": replacement})
            else:
                raise ValueError(f"Unsupported placeholder action: {action}")
            break
    return actions


def transform(original_xml, config):
    root = ET.fromstring(original_xml)
    body = root.find(".//w:body", NS)
    if body is None:
        raise ValueError("DOCX body not found.")
    actions = apply_policies(body, config.get("policies", []))
    serialized = restore_namespaces(ET.tostring(root, encoding="utf-8", xml_declaration=True), original_xml)
    check_root = ET.fromstring(serialized)
    text = "\n".join(compact_text(combined_text(p)) for p in check_root.findall(".//w:body//w:p", NS))
    placeholders = sorted(set(re.findall(r"\{\{[^{}]+\}\}", text)))
    report = {
        "schema_version": 1,
        "actions": actions,
        "validation": {"ok": not placeholders, "remaining_placeholders": placeholders},
        "warnings": [] if not placeholders else [f"Remaining placeholders: {', '.join(placeholders)}"],
    }
    return serialized, report


def run(args):
    return run_stage(args, transform)


if __name__ == "__main__":
    result = run(parse_args())
    raise SystemExit(0 if result["validation"]["ok"] else 2)
