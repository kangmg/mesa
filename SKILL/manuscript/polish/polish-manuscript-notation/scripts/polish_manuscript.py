#!/usr/bin/env python3
"""Apply configured DOCX cleanup stages and publish one validated document."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from docx_transaction import Document, load_engine

ENGINES = {
    "placeholders": "resolve-manuscript-placeholders/scripts/polish_placeholders.py",
    "references": "polish-manuscript-references/scripts/polish_references.py",
    "si_references": "polish-si-references/scripts/polish_si_references.py",
    "methods_to_si": "move-methods-details-to-si/scripts/move_methods_details_to_si.py",
    "notation": "polish-manuscript-notation/scripts/polish_notation.py",
    "equations": "number-manuscript-equations/scripts/number_equations.py",
}


def run(source, output, config, report_path=None):
    source, output = Path(source).resolve(), Path(output).resolve()
    if source == output:
        raise ValueError("Preserve the input document; use a distinct output path")
    if report_path and Path(report_path).resolve() in (source, output):
        raise ValueError("Report path must not overwrite either document")
    stages = config.get("stages")
    if not isinstance(stages, list) or not stages:
        raise ValueError("config.stages must be a nonempty ordered list")
    for stage in stages:
        if stage.get("operation") not in ENGINES or not isinstance(stage.get("config"), dict):
            raise ValueError("Each stage requires a known operation and inline config object")
    document = Document(source)
    report = {"input": str(source), "output": str(output), "stages": [], "validation": {"ok": False}}
    engines = Path(__file__).resolve().parents[2]
    for stage in stages:
        operation = stage["operation"]
        engine = load_engine(engines / ENGINES[operation])
        details = document.apply(engine.transform, stage["config"])
        if not details.get("validation", {}).get("ok"):
            raise ValueError(f"{operation} failed: {details.get('validation', {})}")
        report["stages"].append({"operation": operation, "validation": details["validation"]})
    document.publish(output)
    report["validation"]["ok"] = True
    if report_path:
        Path(report_path).write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-docx", required=True, type=Path)
    parser.add_argument("--output-docx", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--report-json", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.input_docx, args.output_docx, json.loads(args.config.read_text()), args.report_json), indent=2))


if __name__ == "__main__":
    main()
