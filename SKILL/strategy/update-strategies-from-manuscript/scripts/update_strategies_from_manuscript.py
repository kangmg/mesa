#!/usr/bin/env python3
"""Update a computational strategy plan from a completed-strategy manuscript."""

from __future__ import annotations

import sys as _mesa_sys
from pathlib import Path as _MesaPath
_mesa_sys.path.insert(0, str(next(p for p in _MesaPath(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from mesa_io import (output_text_1 as output_text)

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


API_URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = "gpt-5.5"
MAX_ARTIFACT_BYTES = 2 * 1024 * 1024

from strategy_contract import REVISE as UPDATE_PROMPT
from strategy_contract import load_plan, validate_revision
import ast


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Update a computational chemistry strategy plan using an original "
            "strategy artifact and a completed-strategy manuscript."
        )
    )
    parser.add_argument(
        "--original-strategies",
        required=True,
        type=Path,
        help="Original generated_strategies artifact from generate-strategies.",
    )
    parser.add_argument(
        "--manuscript",
        "--result",
        dest="manuscript",
        required=True,
        type=Path,
        help="Outcome classification, result JSON, report, or optional manuscript for the evaluated strategy.",
    )
    parser.add_argument(
        "--completed-strategy-id",
        default="S1",
        help="Completed strategy ID represented by the manuscript. Defaults to S1.",
    )
    parser.add_argument(
        "--supporting-artifact",
        action="append",
        type=Path,
        default=[],
        help="Result evidence or post-strategy literature extraction JSON. May be repeated.",
    )
    parser.add_argument(
        "--target-task",
        default="",
        help="Optional target task if not clear from the original strategy plan.",
    )
    parser.add_argument(
        "--material-domain",
        default="",
        help="Optional material domain if not clear from the original strategy plan.",
    )
    parser.add_argument(
        "--num-next-strategies",
        type=int,
        default=5,
        help="Requested number of updated next strategies. Defaults to 5.",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("OPENAI_MODEL", DEFAULT_MODEL),
        help=f"Model to use. Defaults to OPENAI_MODEL or {DEFAULT_MODEL}.",
    )
    parser.add_argument(
        "--task-note",
        default="",
        help="Optional non-conflicting computational downstream context.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Write updated strategy text to this path.",
    )
    parser.add_argument(
        "--save-response",
        type=Path,
        help="Write the full API response JSON to this path.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs and print request metadata without calling the API.",
    )
    return parser.parse_args()


def validate_artifact(path: Path) -> int:
    if not path.exists():
        raise SystemExit(f"Artifact does not exist: {path}")
    if not path.is_file():
        raise SystemExit(f"Artifact path is not a file: {path}")

    size = path.stat().st_size
    if size > MAX_ARTIFACT_BYTES:
        raise SystemExit(
            f"Artifact is {size} bytes, which exceeds the 2 MB text-artifact limit: {path}"
        )
    return size


def read_artifact(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")


def artifact_block(kind: str, path: Path) -> str:
    content = read_artifact(path)
    return (
        f"BEGIN_ARTIFACT\n"
        f"artifact_path: {path}\n"
        f"artifact_type: {kind}\n"
        f"content:\n{content}\n"
        f"END_ARTIFACT"
    )


def build_prompt(args: argparse.Namespace) -> str:
    blocks = [
        artifact_block("original_strategies", args.original_strategies),
        artifact_block("result", args.manuscript),
    ]
    for path in args.supporting_artifact:
        blocks.append(artifact_block("supporting_artifact", path))

    context = {
        "target_task": args.target_task or None,
        "material_domain": args.material_domain or None,
        "completed_strategy_id": args.completed_strategy_id,
        "requested_num_next_strategies": args.num_next_strategies,
        "task_note": args.task_note or None,
    }

    return (
        f"{UPDATE_PROMPT}\n\n"
        f"Revision context:\n{json.dumps(context, indent=2)}\n\n"
        f"Artifacts:\n\n" + "\n\n".join(blocks)
    )


def build_payload(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "model": args.model,
        "input": [
            {
                "role": "user",
                "content": [{"type": "input_text", "text": build_prompt(args)}],
            }
        ],
    }


from mesa_io import call_openai




def main() -> int:
    args = parse_args()

    if args.num_next_strategies < 1:
        raise SystemExit("--num-next-strategies must be at least 1.")

    artifacts = [args.original_strategies, args.manuscript] + args.supporting_artifact
    sizes = {str(path): validate_artifact(path) for path in artifacts}

    if args.dry_run:
        print(
            json.dumps(
                {
                    "target_task": args.target_task,
                    "material_domain": args.material_domain,
                    "completed_strategy_id": args.completed_strategy_id,
                    "num_next_strategies": args.num_next_strategies,
                    "model": args.model,
                    "artifacts": sizes,
                    "api_url": API_URL,
                    "will_call_api": False,
                },
                indent=2,
            )
        )
        return 0

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is not set.")

    payload = build_payload(args)
    response = call_openai(payload, api_key)

    if args.save_response:
        args.save_response.write_text(json.dumps(response, indent=2), encoding="utf-8")

    text = output_text(response)
    if not text:
        raise SystemExit("No text output found in API response.")

    tree = ast.parse(text)
    if (len(tree.body) != 1 or not isinstance(tree.body[0], ast.Assign)
            or len(tree.body[0].targets) != 1 or not isinstance(tree.body[0].targets[0], ast.Name)
            or tree.body[0].targets[0].id != "updated_strategy_plan"):
        raise ValueError("Output must assign one literal updated_strategy_plan")
    validate_revision(ast.literal_eval(tree.body[0].value), load_plan(args.original_strategies)["target_task"])

    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
