"""Shared manuscript context and paragraph plumbing; no scientific prompts."""
import re
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from mesa_io import compact_text_1 as compact_text, load_env_file_1

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def paragraph_text(p):
    return "".join(t.text or "" for t in p.findall(".//w:t", NS))


def paragraph_style(p):
    style = p.find("./w:pPr/w:pStyle", NS)
    return style.get(f"{{{NS['w']}}}val") if style is not None else ""


def extract_context(path, placeholders, kind):
    context = dict(source_docx=str(path) if path else None, available=path is not None,
                   target_placeholders=placeholders, target_placeholder_presence={},
                   section_outline=[])
    context.update({"near_introduction": []} if kind == "introduction" else
                   {"methods_paragraphs": [], "figure_caption_paragraphs": []})
    context["all_placeholders"] = []
    if path is None:
        return context
    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    paragraphs = [dict(index=i, style=paragraph_style(p), text=compact_text(paragraph_text(p)))
                  for i, p in enumerate(root.findall(".//w:body/w:p", NS), 1)]
    paragraphs = [p for p in paragraphs if p["text"]]
    text = "\n".join(p["text"] for p in paragraphs)
    headings = {"Results and Discussion", "Methods", "References"}
    if kind == "introduction":
        headings.add("Introduction")
    context.update(
        target_placeholder_presence={k: v in text for k, v in placeholders.items()},
        all_placeholders=sorted(set(re.findall(r"\{\{[^{}]+\}\}", text))),
        section_outline=[p for p in paragraphs if p["style"] in {"1", "2", "Heading1", "Heading2"}
                         or p["text"] in headings])
    if kind == "introduction":
        for i, p in enumerate(paragraphs):
            if "{{INTRODUCTION_TEXT}}" in p["text"] or p["text"] == "Introduction":
                context["near_introduction"] = [q["text"] for q in paragraphs[max(0, i-4):i+6]]
                break
    else:
        methods, inside = [], False
        for p in paragraphs:
            if p["text"] == "Methods":
                inside = True
                continue
            if inside and p["style"] == "1":
                break
            if inside:
                methods.append(p["text"])
        context["methods_paragraphs"] = methods[:30]
        context["figure_caption_paragraphs"] = [p["text"] for p in paragraphs
            if re.match(r"Fig\.?\s+(?:S)?\d+\s*\|", p["text"])]
    return context


def load_default_env():
    for path in (Path.cwd() / ".env", Path.cwd() / "DEPENDENCY/.env"):
        load_env_file_1(path)


def build_payload(model, prompt):
    return {"model": model, "input": [{"role": "user", "content": [{"type": "input_text", "text": prompt}]}]}


def split_paragraphs(text):
    normalized = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    return [part.strip() for part in re.split(r"\n\s*\n+", normalized) if part.strip()]


def paragraph_blocks(section, formatter):
    raw = section.get("content_blocks")
    if not isinstance(raw, list):
        raw = [{"type": "paragraph", "text": p} for p in split_paragraphs(section.get("text"))]
    blocks = []
    for block in raw:
        if not isinstance(block, dict):
            continue
        if str(block.get("type") or "").strip().lower() != "paragraph":
            raise ValueError("This section supports only paragraph content blocks")
        text = formatter(str(block.get("text") or "").strip())
        if text:
            blocks.append({"type": "paragraph", "text": text})
    if not blocks:
        raise ValueError("Section must contain at least one paragraph block")
    return blocks
