#!/usr/bin/env python3
"""Apply configured scientific notation formatting to a DOCX."""

from __future__ import annotations

import sys as _mesa_sys
from pathlib import Path as _MesaPath
_mesa_sys.path.insert(0, str(next(p for p in _MesaPath(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from mesa_io import restore_namespaces_1 as restore_namespaces

from docx_transaction import run_stage, parse_args
from word_xml import NS, qn
from manuscript_text import paragraph_text as combined_text
from copy import deepcopy
from typing import Any
from xml.etree import ElementTree as ET


XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def run_rpr(run: ET.Element | None) -> ET.Element | None:
    if run is None:
        return None
    rpr = run.find("./w:rPr", NS)
    return deepcopy(rpr) if rpr is not None else None


def make_run(text: str, rpr: ET.Element | None, subscript: bool = False, superscript: bool = False) -> ET.Element:
    r = ET.Element(qn("w", "r"))
    if rpr is not None or subscript or superscript:
        rpr_new = deepcopy(rpr) if rpr is not None else ET.Element(qn("w", "rPr"))
        if subscript or superscript:
            for existing in list(rpr_new.findall("./w:vertAlign", NS)):
                rpr_new.remove(existing)
            va = ET.SubElement(rpr_new, qn("w", "vertAlign"))
            va.set(qn("w", "val"), "superscript" if superscript else "subscript")
        r.append(rpr_new)
    t = ET.SubElement(r, qn("w", "t"))
    if text.startswith(" ") or text.endswith(" "):
        t.set(XML_SPACE, "preserve")
    t.text = text
    return r


def compile_rules(raw_rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rules = []
    for rule in raw_rules:
        pattern = str(rule.get("pattern") or "")
        segments = rule.get("segments")
        if not pattern or not isinstance(segments, list):
            continue
        rules.append({"pattern": pattern, "segments": segments})
    rules.sort(key=lambda item: len(item["pattern"]), reverse=True)
    return rules


def apply_rules_to_text(text: str, rules: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    pos = 0
    segments: list[dict[str, Any]] = []
    counts = {rule["pattern"]: 0 for rule in rules}
    while pos < len(text):
        matched = None
        for rule in rules:
            if text.startswith(rule["pattern"], pos):
                matched = rule
                break
        if matched is None:
            next_pos = len(text)
            for rule in rules:
                found = text.find(rule["pattern"], pos + 1)
                if found != -1:
                    next_pos = min(next_pos, found)
            segments.append({"text": text[pos:next_pos]})
            pos = next_pos
        else:
            segments.extend(matched["segments"])
            counts[matched["pattern"]] += 1
            pos += len(matched["pattern"])
    return segments, counts


def polish_notation(body: ET.Element, rules: list[dict[str, Any]]) -> tuple[int, dict[str, int]]:
    changed = 0
    total_counts = {rule["pattern"]: 0 for rule in rules}
    for paragraph in list(body):
        if paragraph.tag != qn("w", "p"):
            continue
        paragraph_changed = False
        for run in list(paragraph):
            if run.tag != qn("w", "r"):
                continue
            if run.find(".//w:drawing", NS) is not None:
                continue
            text = combined_text(run)
            if not text:
                continue
            segments, counts = apply_rules_to_text(text, rules)
            if not any(counts.values()):
                continue
            insert_at = list(paragraph).index(run)
            rpr = run_rpr(run)
            paragraph.remove(run)
            offset = 0
            for segment in segments:
                segment_text = str(segment.get("text") or "")
                if not segment_text:
                    continue
                paragraph.insert(
                    insert_at + offset,
                    make_run(
                        segment_text,
                        rpr,
                        bool(segment.get("subscript")),
                        bool(segment.get("superscript")),
                    ),
                )
                offset += 1
            for key, value in counts.items():
                total_counts[key] += value
            paragraph_changed = True
        if paragraph_changed:
            changed += 1
    return changed, total_counts


def transform(original_xml, config):
    rules = compile_rules(config.get("rules", []))
    root = ET.fromstring(original_xml)
    body = root.find(".//w:body", NS)
    if body is None:
        raise ValueError("DOCX body not found.")
    changed, counts = polish_notation(body, rules)
    serialized = restore_namespaces(ET.tostring(root, encoding="utf-8", xml_declaration=True), original_xml)
    report = {
        "schema_version": 1,
        "rule_count": len(rules),
        "changed_paragraph_count": changed,
        "replacement_counts": counts,
        "validation": {"ok": True},
        "warnings": [],
    }
    return serialized, report


def run(args):
    return run_stage(args, transform)


if __name__ == "__main__":
    result = run(parse_args())
    raise SystemExit(0 if result["validation"]["ok"] else 2)
