#!/usr/bin/env python3
"""Classify one assembled strategy outcome with an outer LLM."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "_shared"))
from mesa_io import API_URL, call_openai, output_text_1 as output_text, load_env_file_1

DEFAULT_MODEL = "gpt-5.6-sol"
CLASSES = {
    "finalize",
    "manuscript_ready",
    "repair_current_strategy",
    "extend_strategy",
    "prerequisite",
    "replace_strategy",
    "blocked",
}
OUTPUT_KEYS = {
    "schema_version",
    "strategy_id",
    "classification",
    "reason",
    "evidence_sources",
    "next_run",
    "blocker",
}


class ClassificationError(RuntimeError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Assembled JSON path, or - for stdin")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--model",
        default=os.environ.get("OPENAI_MODEL", DEFAULT_MODEL),
    )
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def load_env() -> None:
    for path in (Path(".env"), Path("DEPENDENCY/.env")):
        load_env_file_1(path)


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ClassificationError(f"File does not exist: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ClassificationError(f"Invalid JSON in {path}: {exc}") from exc


def require_dict(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ClassificationError(f"{label} must be an object")
    return value


def require_list(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise ClassificationError(f"{label} must be a list")
    return value


def require_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ClassificationError(f"{label} must be a non-empty string")
    return value


def validate_input(data: Any) -> dict[str, Any]:
    root = require_dict(data, "input")
    if root.get("schema_version") != "1.0":
        raise ClassificationError("input.schema_version must be 1.0")
    current = require_string(root.get("current_strategy_id"), "current_strategy_id")
    sources = require_dict(root.get("sources"), "sources")
    strategy_source = require_string(
        sources.get("strategy_artifact"), "sources.strategy_artifact"
    )
    context = require_dict(root.get("strategy_context"), "strategy_context")
    strategies = require_list(context.get("strategies"), "strategy_context.strategies")
    strategy_ids = {
        require_string(
            require_dict(item, f"strategy_context.strategies[{index}]").get(
                "strategy_id"
            ),
            f"strategy_context.strategies[{index}].strategy_id",
        )
        for index, item in enumerate(strategies)
    }
    if current not in strategy_ids:
        raise ClassificationError("current_strategy_id is absent from strategy_context")

    diagnoses = require_list(root.get("procedure_diagnoses"), "procedure_diagnoses")
    procedure_ids: set[str] = set()
    diagnosis_sources: set[str] = set()
    for index, item in enumerate(diagnoses):
        diagnosis = require_dict(item, f"procedure_diagnoses[{index}]")
        procedure_id = require_string(
            diagnosis.get("procedure_id"),
            f"procedure_diagnoses[{index}].procedure_id",
        )
        source = require_string(
            diagnosis.get("source"), f"procedure_diagnoses[{index}].source"
        )
        if procedure_id in procedure_ids:
            raise ClassificationError(f"Duplicate procedure diagnosis: {procedure_id}")
        procedure_ids.add(procedure_id)
        diagnosis_sources.add(source)
        gaps = require_list(
            diagnosis.get("execution_gaps"),
            f"procedure_diagnoses[{index}].execution_gaps",
        )

    scientific_sources = collect_sources(
        require_list(root.get("scientific_outputs"), "scientific_outputs"),
        "scientific_outputs",
    )
    missing_sources = collect_sources(
        require_list(root.get("missing_evidence"), "missing_evidence"),
        "missing_evidence",
    )
    return {
        "current": current,
        "strategy_ids": strategy_ids,
        "strategy_source": strategy_source,
        "diagnosis_sources": diagnosis_sources,
        "scientific_sources": scientific_sources,
        "result_sources": scientific_sources | missing_sources,
        "repair_sources": diagnosis_sources | scientific_sources | missing_sources,
        "allowed_sources": {
            strategy_source,
            *diagnosis_sources,
            *scientific_sources,
            *missing_sources,
        },
    }


def collect_sources(items: list[Any], label: str) -> set[str]:
    sources = set()
    for index, item in enumerate(items):
        source = require_string(
            require_dict(item, f"{label}[{index}]").get("source"),
            f"{label}[{index}].source",
        )
        if source in sources:
            raise ClassificationError(f"Duplicate source in {label}: {source}")
        sources.add(source)
    return sources


def build_prompt(data: dict[str, Any]) -> str:
    contract = {
        "task": "Classify one completed computational strategy outcome.",
        "assessment_policy": (
            "Separate thermodynamic assessment from workflow routing. Judge the declared "
            "energy-diagram/descriptor target, not uncomputed kinetics or the entire experimental claim. "
            "Record verdict supported, negative, or unresolved; target is the actual tested quantity. "
            "claim_relation is aligned, partial, or different: activity support cannot replace stability "
            "support. Strength is strong, moderate, weak, or none; unresolved/negative use none. "
            "Keep model scope, borrowed corrections, numerical sensitivity and missing evidence in limitations. "
            "A completed diagnostic or numerical convergence alone is not thermodynamic support."
        ),
        "recoverability_gate": (
            "Choose repair_current_strategy when supplied evidence identifies a "
            "correctable modeling, calculation, execution, convergence, artifact-integrity, "
            "or provenance defect that prevents reliable use of required results, while "
            "the current strategy's central hypothesis, direction, and procedures remain "
            "applicable. The repair must be a bounded rerun, regeneration, or correction; "
            "do not use this class for a new scientific procedure or a changed hypothesis."
            " Generic warn or Non-pass E handling is not a defect without a concrete failed requirement. "
            "Do not reset exhausted R1/R2 repairs under a new name."
        ),
        "epistemic_gate": (
            "Choose blocked only when external conditions or insufficient records "
            "prevent a reliable judgment and the supplied evidence does not support an "
            "actionable in-scope repair. A negative scientific result is not blocked."
        ),
        "ordered_rules_after_gate": [
            {
                "class": "finalize",
                "criterion": (
                    "Positive bounded thermodynamic support is obtained, a user stop boundary "
                    "is reached, or a concrete limitation leaves no defensible continuation. "
                    "A negative or unresolved strategy alone must not end the research loop: "
                    "continue toward positive support through evidence-backed revision. Finalize "
                    "does not mean manuscript readiness or full experimental proof."
                ),
            },
            {
                "class": "extend_strategy",
                "criterion": (
                    "Execution is complete and the strategy's central hypothesis and "
                    "direction remain valid, but one bounded additional computational "
                    "procedure can close a localized scientific evidence gap likely to change the "
                    "verdict. Name its observable, acceptance threshold and stopping condition. "
                    "A larger active region or changed physical model is an extension, not repair."
                ),
            },
            {
                "class": "prerequisite",
                "criterion": (
                    "Actual scientific outputs materially enable another generated "
                    "strategy, and prioritization.rationale supports that relationship."
                ),
            },
            {
                "class": "replace_strategy",
                "criterion": (
                    "The result is negative or unpromising, or recovery requires "
                    "changing the strategy's central hypothesis or direction. The "
                    "workflow must continue toward positive thermodynamic support using an "
                    "evidence-backed replacement within authorized scope. Preserve negative evidence "
                    "and acceptance criteria; do not change the claim to manufacture success."
                ),
            },
        ],
        "evidence_rules": [
            "Use only the supplied input.",
            "Cite exact source strings present in the input.",
            (
                "Every next_run.input_sources item must also appear verbatim in "
                "evidence_sources."
            ),
            "Do not invent facts, sources, strategy IDs, or unsupported findings.",
            "For finalize, cite the strategy artifact and scientific output or missing-evidence record.",
            "For prerequisite, cite the strategy artifact and scientific output.",
            "For replace_strategy, cite the strategy artifact and scientific output.",
            (
                "For repair_current_strategy, cite the strategy artifact and at least one "
                "procedure diagnosis, scientific output, or missing-evidence record that "
                "supports the repair basis."
            ),
            (
                "For extend_strategy, cite the strategy artifact and at least one "
                "scientific output or missing-evidence record."
            ),
            "next_run.report contains 1–6 concise items covering the evidence basis, "
            "next action and expected evidence; no mandatory prefixes or sentence counts.",
        ],
        "output_schema": {
            "schema_version": "1.1",
            "thermodynamic_assessment": {
                "verdict": "supported | negative | unresolved",
                "target": "<actual tested thermodynamic target>",
                "claim_relation": "aligned | partial | different",
                "strength": "strong | moderate | weak | none",
                "limitations": ["<scope, approximations and unresolved evidence>"],
            },
            "strategy_id": "<current_strategy_id>",
            "classification": (
                "finalize | repair_current_strategy | extend_strategy | prerequisite | "
                "replace_strategy | blocked"
            ),
            "reason": "<one concise evidence-based reason>",
            "evidence_sources": ["<exact supplied source>"],
            "next_run": {
                "mode": (
                    "repair_current_strategy | extend_strategy | prerequisite | "
                    "replace_strategy"
                ),
                "target_strategy_id": "<current, referenced, or null>",
                "input_sources": ["<exact evidence source to carry forward>"],
                "report": ["<one complete sentence>", "<up to six total>"],
            },
            "blocker": "<external condition or insufficient record>",
        },
        "null_rules": [
            (
                "next_run is an object only for repair_current_strategy, extend_strategy, "
                "prerequisite, or replace_strategy; otherwise null."
            ),
            (
                "target_strategy_id is current for repair_current_strategy and "
                "extend_strategy, another existing strategy for prerequisite, and null "
                "for replace_strategy."
            ),
            "blocker is a string only for blocked; otherwise null.",
        ],
        "response_rule": "Return exactly one JSON object and no Markdown.",
    }
    return json.dumps(
        {"contract": contract, "strategy_outcome_input": data},
        indent=2,
        ensure_ascii=False,
    )


def build_payload(data: dict[str, Any], model: str) -> dict[str, Any]:
    return {
        "model": model,
        "input": [
            {
                "role": "user",
                "content": [{"type": "input_text", "text": build_prompt(data)}],
            }
        ],
    }


def parse_output(response: dict[str, Any]) -> dict[str, Any]:
    text = output_text(response).strip()
    if not text:
        raise ClassificationError("No text output found in API response")
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return require_dict(json.loads(text), "LLM output")
    except json.JSONDecodeError as exc:
        raise ClassificationError(f"LLM output is not valid JSON: {exc}") from exc


def validate_classification(
    result: Any, input_data: dict[str, Any]
) -> dict[str, Any]:
    metadata = validate_input(input_data)
    output = require_dict(result, "classification")
    modern = output.get("schema_version") == "1.1"
    keys = OUTPUT_KEYS | ({"thermodynamic_assessment"} if modern else set())
    if set(output) != keys:
        raise ClassificationError(
            f"Classification keys must be exactly {sorted(keys)}"
        )
    if output.get("schema_version") not in {"1.0", "1.1"}:
        raise ClassificationError("Unsupported classification schema_version")
    if modern:
        assessment = require_dict(output["thermodynamic_assessment"], "thermodynamic_assessment")
        if set(assessment) != {"verdict", "target", "claim_relation", "strength", "limitations"}:
            raise ClassificationError("Invalid thermodynamic assessment fields")
        require_string(assessment["target"], "thermodynamic_assessment.target")
        if (assessment["verdict"] not in {"supported", "negative", "unresolved"}
                or assessment["claim_relation"] not in {"aligned", "partial", "different"}
                or assessment["strength"] not in {"strong", "moderate", "weak", "none"}):
            raise ClassificationError("Invalid thermodynamic assessment values")
        if (assessment["verdict"] == "supported") == (assessment["strength"] == "none"):
            raise ClassificationError("Thermodynamic verdict and strength disagree")
        for item in require_list(assessment["limitations"], "limitations"):
            require_string(item, "limitation")
        if output.get("classification") == "manuscript_ready":
            raise ClassificationError("manuscript_ready is legacy-only; use finalize")
    if output.get("strategy_id") != metadata["current"]:
        raise ClassificationError("classification.strategy_id does not match input")
    classification = output.get("classification")
    if classification not in CLASSES:
        raise ClassificationError(f"Unknown classification: {classification!r}")
    require_string(output.get("reason"), "classification.reason")

    evidence_sources = [
        require_string(item, f"classification.evidence_sources[{index}]")
        for index, item in enumerate(
            require_list(output.get("evidence_sources"), "classification.evidence_sources")
        )
    ]
    if not evidence_sources or len(evidence_sources) != len(set(evidence_sources)):
        raise ClassificationError(
            "classification.evidence_sources must be non-empty and unique"
        )
    invented = sorted(set(evidence_sources) - metadata["allowed_sources"])
    if invented:
        raise ClassificationError(f"Invented evidence sources: {invented}")
    if modern and assessment["verdict"] in {"supported", "negative"}:
        if not set(evidence_sources) & metadata["scientific_sources"]:
            raise ClassificationError("A thermodynamic verdict requires scientific evidence")

    validate_next_run(output, classification, metadata, evidence_sources)
    validate_blocker(output, classification)

    if classification == "finalize":
        sources = metadata["scientific_sources"] if modern and assessment["verdict"] != "unresolved" else metadata["result_sources"]
        if metadata["strategy_source"] not in evidence_sources or not set(evidence_sources) & sources:
            raise ClassificationError("finalize requires strategy and eligible result evidence")

    if classification in {
        "manuscript_ready",
        "prerequisite",
        "replace_strategy",
    }:
        if metadata["strategy_source"] not in evidence_sources:
            raise ClassificationError(
                f"{classification} must cite the strategy artifact"
            )
        if not set(evidence_sources) & metadata["scientific_sources"]:
            raise ClassificationError(
                f"{classification} must cite at least one scientific output"
            )
    if classification == "extend_strategy":
        if metadata["strategy_source"] not in evidence_sources:
            raise ClassificationError(
                "extend_strategy must cite the strategy artifact"
            )
        if not set(evidence_sources) & metadata["result_sources"]:
            raise ClassificationError(
                "extend_strategy must cite scientific output or missing evidence"
            )
    if classification == "repair_current_strategy":
        if metadata["strategy_source"] not in evidence_sources:
            raise ClassificationError(
                "repair_current_strategy must cite the strategy artifact"
            )
        if not set(evidence_sources) & metadata["repair_sources"]:
            raise ClassificationError(
                "repair_current_strategy must cite a procedure diagnosis, scientific "
                "output, or missing-evidence record"
            )
    return output


def validate_next_run(
    output: dict[str, Any],
    classification: str,
    metadata: dict[str, Any],
    evidence_sources: list[str],
) -> None:
    next_run = output.get("next_run")
    active_classes = {
        "repair_current_strategy",
        "extend_strategy",
        "prerequisite",
        "replace_strategy",
    }
    if classification not in active_classes:
        if next_run is not None:
            raise ClassificationError("next_run must be null for this class")
        return
    next_run = require_dict(next_run, "classification.next_run")
    expected_keys = {"mode", "target_strategy_id", "input_sources", "report"}
    if set(next_run) != expected_keys:
        raise ClassificationError(
            f"next_run keys must be exactly {sorted(expected_keys)}"
        )
    if next_run.get("mode") != classification:
        raise ClassificationError("next_run.mode must match classification")

    target = next_run.get("target_strategy_id")
    if classification in {"repair_current_strategy", "extend_strategy"}:
        if target != metadata["current"]:
            raise ClassificationError(
                f"{classification} must target the current strategy"
            )
    elif classification == "prerequisite":
        valid_targets = metadata["strategy_ids"] - {metadata["current"]}
        if target not in valid_targets:
            raise ClassificationError(
                "prerequisite must target another generated strategy"
            )
    elif target is not None:
        raise ClassificationError(
            "replace_strategy target_strategy_id must be null"
        )

    input_sources = [
        require_string(item, f"classification.next_run.input_sources[{index}]")
        for index, item in enumerate(
            require_list(
                next_run.get("input_sources"),
                "classification.next_run.input_sources",
            )
        )
    ]
    if not input_sources or len(input_sources) != len(set(input_sources)):
        raise ClassificationError("next_run.input_sources must be non-empty and unique")
    invalid_sources = sorted(set(input_sources) - set(evidence_sources))
    if invalid_sources:
        raise ClassificationError(
            f"next_run.input_sources are not cited evidence: {invalid_sources}"
        )
    if classification == "repair_current_strategy":
        required_run_sources = metadata["repair_sources"]
    elif classification == "extend_strategy":
        required_run_sources = metadata["result_sources"]
    else:
        required_run_sources = metadata["scientific_sources"]
    if not set(input_sources) & required_run_sources:
        raise ClassificationError(
            f"next_run.input_sources lack eligible evidence for {classification}"
        )

    report = [
        require_string(item, f"classification.next_run.report[{index}]")
        for index, item in enumerate(
            require_list(next_run.get("report"), "classification.next_run.report")
        )
    ]
    if not report or len(report) > 6:
        raise ClassificationError(
            "next_run.report must contain between one and six nonempty items"
        )


def validate_blocker(output: dict[str, Any], classification: str) -> None:
    blocker = output.get("blocker")
    if classification == "blocked":
        require_string(blocker, "classification.blocker")
    elif blocker is not None:
        raise ClassificationError("blocker must be null for this class")


def main() -> int:
    args = parse_args()
    try:
        input_data = require_dict(json.load(sys.stdin) if str(args.input) == "-" else load_json(args.input), "input")
        validate_input(input_data)
        if args.dry_run:
            print(
                json.dumps(
                    {
                        "input": str(args.input),
                        "output": str(args.output),
                        "model": args.model,
                        "will_call_api": False,
                    },
                    indent=2,
                )
            )
            return 0
        load_env()
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ClassificationError(
                "OPENAI_API_KEY is not set in the environment, .env, or DEPENDENCY/.env"
            )
        response = call_openai(build_payload(input_data, args.model), api_key)
        result = validate_classification(parse_output(response), input_data)
        if result["schema_version"] != "1.1":
            raise ClassificationError("New classifications must use schema 1.1")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except ClassificationError as exc:
        raise SystemExit(str(exc)) from exc
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
