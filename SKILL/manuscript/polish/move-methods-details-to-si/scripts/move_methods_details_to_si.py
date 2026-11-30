#!/usr/bin/env python3
"""Move detailed geometry-optimization Methods text into SI by compressing Methods in a DOCX."""

from __future__ import annotations

import sys as _mesa_sys
from pathlib import Path as _MesaPath
_mesa_sys.path.insert(0, str(next(p for p in _MesaPath(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from mesa_io import write_json_2 as write_json, write_text_1 as write_text, compact_text_1 as compact_text

import argparse
from docx_transaction import Document
import json
from word_xml import NS, qn
from manuscript_text import paragraph_text as combined_text
from mesa_io import restore_namespaces_1 as restore_document_namespace_declarations
import re
from copy import deepcopy
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
DEFAULT_CONFIG = {
    "start_patterns": [r"^Geometry optimization\b"],
    "continuation_patterns": [
        r"^Relaxations used\b",
        r"^A total of \d+ .* structures were relaxed\b",
        r"\bconverg",
        r"\brelax",
    ],
    "replacement_text": (
        "Geometry optimization Geometry optimizations were performed consistently for the modeled structures; "
        "the detailed relaxation settings and convergence information are provided in the Supporting Information."
    ),
}


def paragraph_ppr(p: ET.Element | None) -> ET.Element | None:
    if p is None:
        return None
    ppr = p.find("./w:pPr", NS)
    return deepcopy(ppr) if ppr is not None else None


def make_paragraph(text: str, ppr: ET.Element | None = None) -> ET.Element:
    p = ET.Element(qn("w", "p"))
    if ppr is not None:
        p.append(deepcopy(ppr))
    run = ET.SubElement(p, qn("w", "r"))
    t = ET.SubElement(run, qn("w", "t"))
    if text.startswith(" ") or text.endswith(" "):
        t.set(XML_SPACE, "preserve")
    t.text = text
    return p


def load_config(path: Path | None) -> dict[str, Any]:
    if path is None or not path.exists():
        return DEFAULT_CONFIG
    data = json.loads(path.read_text(encoding="utf-8"))
    config = dict(DEFAULT_CONFIG)
    if isinstance(data, dict):
        config.update(data)
    return config


def matches_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def find_detail_block(body: ET.Element, config: dict[str, Any]) -> tuple[int, int]:
    children = list(body)
    start = None
    end = None
    start_patterns = [str(item) for item in config.get("start_patterns", [])]
    continuation_patterns = [str(item) for item in config.get("continuation_patterns", [])]
    for idx, child in enumerate(children):
        if child.tag != qn("w", "p"):
            continue
        text = compact_text(combined_text(child))
        if matches_any(text, start_patterns):
            start = idx
            end = idx + 1
            continue
        if start is not None and end == idx:
            if matches_any(text, continuation_patterns):
                end = idx + 1
                continue
            break
    if start is None or end is None or end <= start:
        raise ValueError("Could not locate the configured Methods detail block.")
    return start, end


def transform(original_xml, config):
    config = {**DEFAULT_CONFIG, **config}
    document = ET.fromstring(original_xml)
    body = document.find(".//w:body", NS)
    if body is None:
        raise ValueError("DOCX document body not found.")
    replacement = str(config.get("replacement_text") or DEFAULT_CONFIG["replacement_text"])
    start, end = find_detail_block(body, config)
    children = list(body)
    removed = [compact_text(combined_text(child)) for child in children[start:end] if child.tag == qn("w", "p")]
    ppr = paragraph_ppr(children[start])
    for child in children[start:end]:
        body.remove(child)
    body.insert(start, make_paragraph(replacement, ppr))
    serialized = ET.tostring(document, encoding="utf-8", xml_declaration=True)
    serialized = restore_document_namespace_declarations(serialized, original_xml)

    root = ET.fromstring(serialized)
    all_text = "\n".join(compact_text(combined_text(p)) for p in root.findall(".//w:body/w:p", NS))
    removed_present_counts = {paragraph: all_text.count(paragraph) for paragraph in removed if paragraph}
    validation = {
        "removed_paragraph_count": len(removed),
        "replacement_present": replacement in all_text,
        "removed_paragraphs_not_duplicated": all(count <= 1 for count in removed_present_counts.values()),
    }
    validation["ok"] = bool(removed) and bool(validation["replacement_present"]) and bool(validation["removed_paragraphs_not_duplicated"])
    return serialized, {
        "schema_version": 1,
        "mode": "replace-geometry-optimization-block",
        "removed_paragraphs": removed,
        "replacement_paragraph": replacement,
        "config": config,
        "validation": validation,
        "warnings": [] if validation["ok"] else ["Move validation failed; inspect DOCX text manually."],
    }


def move_details(input_docx, output_docx, config):
    if input_docx.resolve() == output_docx.resolve():
        raise SystemExit("Refusing to overwrite the input DOCX.")
    document = Document(input_docx)
    report = document.apply(transform, config)
    if report["validation"]["ok"]:
        document.publish(output_docx)
    report.update(input_docx=str(input_docx), output_docx=str(output_docx))
    return report


def report_markdown(report: dict[str, Any]) -> str:
    lines = ["# Methods To SI Move Report", "", f"- Output DOCX: `{report['output_docx']}`", f"- ok: `{report['validation']['ok']}`", ""]
    lines.extend(["## Replacement", "", report["replacement_paragraph"], ""])
    lines.extend(["## Removed Paragraphs", ""])
    for paragraph in report["removed_paragraphs"]:
        lines.append(f"- {paragraph}")
    return "\n".join(lines).rstrip() + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-docx", required=True, help="DOCX with SI details already inserted.")
    parser.add_argument("--output-docx", required=True, help="Output DOCX with compressed Methods.")
    parser.add_argument("--report-json", default="", help="Optional report JSON path.")
    parser.add_argument("--report-md", default="", help="Optional report Markdown path.")
    parser.add_argument("--config", default="", help="Optional JSON config with start_patterns, continuation_patterns, and replacement_text.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = move_details(Path(args.input_docx), Path(args.output_docx), load_config(Path(args.config) if args.config else None))
    output = Path(args.output_docx)
    if args.report_json:
        write_json(Path(args.report_json), report)
    if args.report_md:
        write_text(Path(args.report_md), report_markdown(report))
    print(f"Wrote {output}")
    if not report["validation"]["ok"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
