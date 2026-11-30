"""Shared PDF extraction transport, validated publication and exact-input reuse."""
import argparse
import ast
import base64
import hashlib
import json
import os
import tempfile
from pathlib import Path

from mesa_io import call_openai, output_text_1 as output_text

DEFAULT_MODEL = "gpt-5.5"
MAX_FILE_BYTES = 50 * 1024 * 1024
ASSIGNMENTS = {
    "strategy": ("paper_decomposition", {"problem", "axioms", "hypothesis", "experiment", "results", "conclusion"}),
    "general": ("paper_general_insight", {"paper", "central_thesis", "field_problem", "conceptual_framework",
        "general_mechanisms", "design_principles", "representative_examples", "methods_and_tools",
        "challenges", "opportunities", "actionable_takeaways", "open_questions", "short_summary"}),
}


def validate_assignment(text, role):
    name, required = ASSIGNMENTS[role]
    try:
        tree = ast.parse(text)
        statement, = tree.body
        if not isinstance(statement, ast.Assign) or len(statement.targets) != 1:
            raise ValueError("Expected one assignment")
        target = statement.targets[0]
        if not isinstance(target, ast.Name) or target.id != name:
            raise ValueError(f"Expected assignment to {name}")
        value = ast.literal_eval(statement.value)
        if not isinstance(value, dict) or not required <= value.keys():
            raise ValueError("Missing required extraction fields")
    except (SyntaxError, ValueError, TypeError) as exc:
        raise SystemExit(f"Invalid {role} extraction: {exc}") from exc


def read_pdf(path):
    if not path.is_file() or path.suffix.lower() != ".pdf":
        raise SystemExit(f"Expected a local PDF file: {path}")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise SystemExit("PDF exceeds the 50 MB file-input limit")
    data = path.read_bytes()
    if len(data) > MAX_FILE_BYTES:
        raise SystemExit("PDF exceeds the 50 MB file-input limit")
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-4096:]:
        raise SystemExit("PDF header or EOF marker is missing")
    return data


def run(role, prompt, validator=None, argv=None):
    parser = argparse.ArgumentParser(description=f"Extract {role} evidence from a local PDF.")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--model", default=os.environ.get("OPENAI_MODEL", DEFAULT_MODEL))
    parser.add_argument("--task-note", default="")
    if role == "general":
        parser.add_argument("--topic", default="")
    parser.add_argument("--save-response", type=Path, help="One validated response JSON; identical requests reuse it.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    data = read_pdf(args.pdf)
    if getattr(args, "topic", ""):
        prompt += f"\n\nFocus topic: {args.topic}"
    if args.task_note:
        prompt += f"\n\nAdditional user context: {args.task_note}"
    identity = {"version": 1, "role": role, "model": args.model, "filename": args.pdf.name,
                "pdf_sha256": hashlib.sha256(data).hexdigest(), "prompt": prompt}
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    if args.dry_run:
        print(json.dumps({"pdf": str(args.pdf), "bytes": len(data), "model": args.model,
                          "role": role, "request_key": key, "will_call_api": False}, indent=2))
        return 0
    validate = validator or (lambda text: validate_assignment(text, role))
    destination = args.save_response
    reused = bool(destination and destination.exists())
    if reused:
        response = json.loads(destination.read_text())
        if not isinstance(response, dict) or response.get("_mesa_extraction", {}).get("request_key") != key:
            raise SystemExit("Existing response has different or unverified inputs; use a new output path")
    else:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise SystemExit("OPENAI_API_KEY is not set.")
        payload = {"model": args.model, "input": [{"role": "user", "content": [
            {"type": "input_file", "filename": args.pdf.name,
             "file_data": "data:application/pdf;base64," + base64.b64encode(data).decode("ascii")},
            {"type": "input_text", "text": prompt}]}]}
        response = call_openai(payload, api_key, timeout=120 if role == "experiment" else 180)
    if not isinstance(response, dict) or response.get("status") not in (None, "completed"):
        raise SystemExit("Extraction response is not complete")
    text = output_text(response)
    if not text.strip():
        raise SystemExit("No text output found in API response")
    validate(text)
    if destination and not reused:
        response["_mesa_extraction"] = {"request_key": key, "role": role, "pdf_sha256": identity["pdf_sha256"]}
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Publish exclusively: a concurrent writer must never replace a finalized response.
        with tempfile.NamedTemporaryFile(mode="w", dir=destination.parent, delete=False) as handle:
            temporary = Path(handle.name)
            try:
                json.dump(response, handle, indent=2)
                handle.flush()
                os.link(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)
    print(text)
    return 0
