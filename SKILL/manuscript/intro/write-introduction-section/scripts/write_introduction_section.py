#!/usr/bin/env python3
"""Write a manuscript Introduction section from collected evidence."""

from __future__ import annotations

import sys as _mesa_sys
from pathlib import Path as _MesaPath
_mesa_sys.path.insert(0, str(next(p for p in _MesaPath(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from mesa_io import (write_json_2 as write_json, write_text_1 as write_text, compact_text_1 as compact_text, load_env_file_1 as load_env_file, output_text_2 as output_text, parse_json_text_1 as parse_json_text, read_json_1 as read_json)

from manuscript_text import build_payload, load_default_env, split_paragraphs, paragraph_text, paragraph_style, extract_context, paragraph_blocks

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.numeric_precision import format_numeric_precision, overprecise_decimal_literals


API_URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = "gpt-5.5"
SCHEMA_VERSION = 1
SECTION_ID = "introduction"
SECTION_TITLE = ""
TARGET_PLACEHOLDERS = {"text": "{{INTRODUCTION_TEXT}}"}
MIN_PARAGRAPHS = 2
MAX_PARAGRAPHS = 3
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

INTRODUCTION_PROMPT = """You are writing the Introduction section of a computational chemistry manuscript for heterogeneous catalysis.

You will receive:
1. A compact Introduction evidence digest. This is the factual source for Introduction claims.
2. A compact manuscript context extracted from a DOCX. This is only for continuity and placeholder awareness.

Write manuscript-ready academic Introduction prose from only the provided evidence.

Strict rules:
1. Return JSON only.
2. Return exactly one section object in a top-level "sections" list.
3. The section must have section_id "introduction", title "", small_title "", render_title false, and content_blocks.
4. Write 2-3 cohesive paragraph content_blocks total. Each block must be {"type": "paragraph", "text": "..."}.
5. Build a literature-led narrative following the narrative_order and writing_profile fields in the digest. Do not impose a reaction, material, dopant, electrolyte, or mechanism that is not present in the digest.
6. Use selected-strategy or project-positioning content only in the final paragraph for the present-work framing. Do not write strategy/procedure language.
7. Do not write internal workflow language, including: strategy, procedure, workflow, source, digest, JSON, artifact, manifest, skill, prompt, writer, P001-style ids, C001-style ids, file paths, project paths, or code filenames.
8. Do not mention figures, tables, Results values, calculation counts, execution outcomes, or figure captions.
9. Do not add citations, citation placeholders, bracketed reference numbers, or author-year parentheticals.
10. Do not include equations, bullet lists, markdown, or headings inside paragraph text.
11. Do not overclaim. Avoid "prove", "fully explain", "complete mechanism", or equivalent language.
12. Do not introduce unsupported electronic-analysis objectives such as projected density of states, Bader analysis, charge transfer, or electronic descriptors.
13. Avoid the word "limitations"; use ordinary manuscript phrasing such as "challenges" or "constraints" if needed. Do not write a standalone limitations paragraph. The Introduction should end with the objective and rationale of the present computational study.
14. In public prose, write non-integer numbers with at most two decimal places; keep integers as integers.

Return schema:
{
  "sections": [
    {
      "section_id": "introduction",
      "title": "",
      "small_title": "",
      "render_title": false,
      "content_blocks": [
        {"type": "paragraph", "text": "Academic prose."}
      ]
    }
  ],
  "missing_details": [
    "Concise missing factual detail that would improve the Introduction."
  ]
}
"""

FORBIDDEN_PATTERNS = [
    r"\bselected strategy\b",
    r"\bstrategy_id\b",
    r"\bprocedure\b",
    r"\bprocedures\b",
    r"\bworkflow\b",
    r"\bdigest\b",
    r"\bjson\b",
    r"\bartifact\b",
    r"\bartifacts\b",
    r"\bmanifest\b",
    r"\bmanifests\b",
    r"\bskill\b",
    r"\bskills\b",
    r"\bprompt\b",
    r"\bwriter\b",
    r"\bplanned\b",
    r"\bintended\b",
    r"\bto be tested\b",
    r"\bif supported\b",
    r"\bwill be\b",
    r"\bP\d{3}\b",
    r"\bC\d{3}\b",
    r"\bTASK_[A-Za-z0-9_]+\b",
    r"\bproject/",
    r"/home/",
    r"\b[A-Za-z0-9_.-]+\.json\b",
    r"\b[A-Za-z0-9_.-]+\.py\b",
]

PROHIBITED_CONTENT_PATTERNS = [
    r"\bFig\.?\s+S?\d+\b",
    r"\bfigure\s+\d+\b",
    r"\bTable\s+\d+\b",
    r"\bResults and Discussion\b",
    r"\bcalculation count\b",
    r"\ball \d+\b",
    r"\b\d+\s+relaxations\b",
    r"\bprove\b",
    r"\bproves\b",
    r"\bproved\b",
    r"\bfully explain\b",
    r"\bcomplete mechanism\b",
    r"\belectronic descriptor",
    r"\belectronic and structural descriptor",
    r"\bprojected density of states\b",
    r"\bPDOS\b",
    r"\bBader\b",
    r"\bcharge transfer\b",
]

CITATION_PATTERNS = [
    r"\{\{cite:",
    r"@[A-Za-z0-9_:-]+",
    r"\[(?:\d+|[,\s\d]+)\]",
    r"\([A-Z][A-Za-z-]+(?:\s+et\s+al\.)?,?\s+\d{4}\)",
]

LIMITATION_PATTERNS = [
    r"\bnot included\b",
    r"\bnot calculated\b",
    r"\bnot available\b",
    r"\bunavailable\b",
    r"\bfuture work\b",
    r"\blimitation(?:s)?\b",
]


def extract_docx_context(path):
    return extract_context(path, TARGET_PLACEHOLDERS, "introduction")


from mesa_io import call_openai


def default_outdir(digest: Path) -> Path:
    if digest.name == "introduction_writer_digest.json" and digest.parent.name == "evidence":
        return digest.parent.parent / "text"
    return digest.parent / "text"


def build_prompt(digest: dict[str, Any], context: dict[str, Any]) -> str:
    return (
        f"{INTRODUCTION_PROMPT}\n\n"
        f"Introduction writer digest:\n{json.dumps(digest, indent=2, ensure_ascii=False)}\n\n"
        f"Manuscript context:\n{json.dumps(context, indent=2, ensure_ascii=False)}\n"
    )


def normalize_one_section(section: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(section, dict):
        raise ValueError("Introduction section must be a JSON object.")
    blocks = paragraph_blocks(section, format_numeric_precision)
    text = "\n\n".join(block["text"] for block in blocks)
    return {
        "section_id": SECTION_ID,
        "title": "",
        "small_title": "",
        "render_title": False,
        "text": text,
        "content_blocks": blocks,
    }


def normalize_sections(parsed: dict[str, Any]) -> list[dict[str, Any]]:
    raw_sections = parsed.get("sections")
    if isinstance(raw_sections, list) and raw_sections:
        return [normalize_one_section(raw_sections[0])]
    if isinstance(parsed.get("section"), dict):
        return [normalize_one_section(parsed["section"])]
    raise ValueError("Output JSON must contain a non-empty sections list or section object.")


def pattern_hits(text: str, patterns: list[str]) -> list[str]:
    return [pattern for pattern in patterns if re.search(pattern, text, flags=re.IGNORECASE)]


def validate_sections(sections: list[dict[str, Any]], digest: dict[str, Any]) -> dict[str, Any]:
    full_text = "\n".join(
        part
        for section in sections
        for part in [section.get("title", ""), section.get("small_title", ""), section.get("text", "")]
    )
    forbidden = pattern_hits(full_text, FORBIDDEN_PATTERNS)
    prohibited = pattern_hits(full_text, PROHIBITED_CONTENT_PATTERNS)
    citations = pattern_hits(full_text, CITATION_PATTERNS)
    limitations = pattern_hits(full_text, LIMITATION_PATTERNS)
    overprecise = overprecise_decimal_literals(full_text)
    paragraph_count = sum(len(section.get("content_blocks", [])) for section in sections)
    role_mentions = {}
    for role in digest.get("narrative_order", []):
        if role == "present_work_framing":
            continue
        role_mentions[role] = any(
            role == point.get("role")
            and any(keyword.lower() in full_text.lower() for keyword in keyword_hints_for_role(role, digest))
            for point in digest.get("evidence_points", [])
        )
    ok = (
        len(sections) == 1
        and not forbidden
        and not prohibited
        and not citations
        and not limitations
        and not overprecise
        and MIN_PARAGRAPHS <= paragraph_count <= MAX_PARAGRAPHS
    )
    return {
        "ok": ok,
        "section_count": len(sections),
        "paragraph_count": paragraph_count,
        "forbidden_patterns": forbidden,
        "prohibited_content_patterns": prohibited,
        "citation_patterns": citations,
        "limitation_patterns": limitations,
        "overprecise_decimal_literals": overprecise,
        "role_mentions_heuristic": role_mentions,
    }


def keyword_hints_for_role(role: str, digest: dict[str, Any]) -> list[str]:
    profile = digest.get("writing_profile", {})
    if isinstance(profile, dict):
        for item in profile.get("introduction_roles", []):
            if isinstance(item, dict) and item.get("role") == role:
                return [str(word) for word in item.get("keywords", []) if str(word)]
    hints: list[str] = []
    for point in digest.get("evidence_points", []):
        if point.get("role") == role:
            hints.extend(re.findall(r"[A-Za-z][A-Za-z0-9_+-]{3,}", str(point.get("claim", "")))[:8])
    return hints[:12]


def clean_deterministic_text(text: str) -> str:
    text = re.sub(r"\[(?:\d+|[,\s\d]+)\]", "", str(text))
    text = re.sub(r"\bFig\.?\s+S?\d+\b", "the manuscript", text)
    text = re.sub(r"\blimitation(?:s)?\b", "constraint", text, flags=re.IGNORECASE)
    return compact_text(text)


def deterministic_sections(digest: dict[str, Any]) -> list[dict[str, Any]]:
    by_role: dict[str, list[str]] = {}
    for point in digest.get("evidence_points", []):
        by_role.setdefault(point.get("role", ""), []).append(point.get("claim", ""))
    positioning = digest.get("project_positioning", {})
    literature_paragraphs: list[str] = []
    for role in digest.get("narrative_order", []):
        if role == "present_work_framing":
            continue
        claims = [claim for claim in by_role.get(role, []) if claim]
        if not claims:
            continue
        text = claims[0] if len(claims) == 1 else f"{claims[0]} {claims[1]}"
        literature_paragraphs.append(clean_deterministic_text(text))
        if len(literature_paragraphs) >= MAX_PARAGRAPHS - 1:
            break
    if not literature_paragraphs:
        literature_paragraphs.append(
            "The collected literature establishes the broader catalytic motivation and the need to connect material design with reaction-relevant thermodynamic descriptors."
        )
    framing = positioning.get("present_work_question") or positioning.get("present_work_gap") or positioning.get("selected_strategy_title")
    if framing:
        final_paragraph = f"The present computational study addresses {clean_deterministic_text(framing)}."
    else:
        final_paragraph = (
            "The present computational analysis therefore focuses on the modeled catalyst structures, "
            "adsorbate states, and free-energy quantities available in the project evidence."
        )
    paragraphs = [*literature_paragraphs, final_paragraph][:MAX_PARAGRAPHS]
    return [normalize_one_section({"content_blocks": [{"type": "paragraph", "text": text} for text in paragraphs]})]


def assemble_output(
    digest_path: Path,
    manuscript_docx: Path | None,
    digest: dict[str, Any],
    context: dict[str, Any],
    sections: list[dict[str, Any]],
    missing_details: list[str],
    source: str,
) -> dict[str, Any]:
    validation = validate_sections(sections, digest)
    return {
        "schema_version": SCHEMA_VERSION,
        "strategy_id": digest.get("strategy_id", ""),
        "source_digest": str(digest_path),
        "source_manuscript_docx": str(manuscript_docx) if manuscript_docx else None,
        "section_source": source,
        "target_placeholders": TARGET_PLACEHOLDERS,
        "sections": sections,
        "missing_details": missing_details,
        "validation": validation,
        "manuscript_context_path": "manuscript_context.json",
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    from section_writer import run_sections
    return run_sections(args, globals(), "introduction")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--debug", action="store_true", help="Save prompt, raw response, and context diagnostics.")
    parser.add_argument("--refresh", action="store_true", help="Regenerate instead of reusing an identical validated LLM result.")
    parser.add_argument("--digest", required=True, help="Path to introduction_writer_digest.json.")
    parser.add_argument("--manuscript-docx", default="", help="Optional manuscript DOCX used only for compact context extraction.")
    parser.add_argument("--outdir", default="", help="Output directory. Defaults to sibling text/ directory.")
    parser.add_argument("--model", default=os.environ.get("OPENAI_MODEL", DEFAULT_MODEL), help=f"OpenAI model. Defaults to OPENAI_MODEL or {DEFAULT_MODEL}.")
    parser.add_argument("--no-llm", action="store_true", help="Write deterministic smoke-test output without calling OpenAI.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = run(args)
    outdir = Path(args.outdir) if args.outdir else default_outdir(Path(payload["source_digest"]))
    print(f"Wrote {outdir / 'introduction_section_text.json'}")
    if args.debug:
        print(f"Wrote {outdir / 'manuscript_context.json'}")
    if not payload.get("validation", {}).get("ok"):
        sys.exit(2)


if __name__ == "__main__":
    main()
