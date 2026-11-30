"""Orchestration layer for the modular reaction-energy evaluator."""

from __future__ import annotations

from typing import Any

from .comparison import evaluate_competing_reactions
from .errors import MesaValidationError
from .evaluators import evaluate_generic, evaluate_her, evaluate_oer, evaluate_schema_reduction
from .input_parsers import normalise_energy_input
from .llm_guidance import llm_guidance_payload
from .nomenclature import detect_reaction_type
from .output import standard_output
from .reporting import markdown_report
from .routing import build_volcano_handoff
from .utils import resolve_path, safe_string


def evaluate_energy_table(input_data: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
    if input_data.get("experiment"):
        raise MesaValidationError("Use the quantitative-comparison assembler with explicit quantities, units and conditions; untyped experiment subtraction is retired")
    step_column, steps, catalysts, values, input_record, warnings = normalise_energy_input(input_data, context)
    requested_type = safe_string(input_data.get("reaction_type") or input_data.get("reaction") or "auto")
    reaction_type, detect_warnings, reaction_metadata = detect_reaction_type(requested_type, steps)
    warnings.extend(detect_warnings)

    if reaction_type == "HER":
        evaluated, ranking, eval_warnings = evaluate_her(catalysts, steps, values, reaction_metadata)
    elif reaction_type == "OER":
        evaluated, ranking, eval_warnings = evaluate_oer(catalysts, steps, values, reaction_metadata, input_data)
    elif reaction_type in {"NO3RR", "NO2RR", "NRR", "CO2RR", "ORR"} or reaction_metadata.get("reaction_class") == "reduction":
        evaluated, ranking, eval_warnings = evaluate_schema_reduction(catalysts, steps, values, reaction_metadata, input_data)
    else:
        evaluated, ranking, eval_warnings = evaluate_generic(catalysts, steps, values, reaction_metadata, input_data)
    warnings.extend(eval_warnings)

    ranking_statuses = {row.get("ranking_status", "standard_descriptor_ranking") for row in ranking}
    ranking_status = next(iter(ranking_statuses)) if len(ranking_statuses) == 1 else "mixed_ranking_basis"
    thermodynamic_ranking_resolved = bool(ranking) and all(
        row.get("thermodynamic_ranking_resolved", True) for row in ranking
    )

    skill_handoff = build_volcano_handoff(
        input_data=input_data,
        reaction_type=reaction_type,
        reaction_metadata=reaction_metadata,
        steps=steps,
        catalysts=catalysts,
        values=values,
        results=evaluated,
        ranking=ranking,
    )

    data = {
        "reaction_type": reaction_type,
        "reaction_metadata": reaction_metadata,
        "step_column": step_column,
        "steps": steps,
        "catalysts": catalysts,
        "values": values if input_data.get("include_values_in_output", False) else None,
        "ranking": ranking,
        "ranking_status": ranking_status,
        "thermodynamic_ranking_resolved": thermodynamic_ranking_resolved,
        "performance_ranking_definitive": False,
        "all_downhill_across_catalysts": skill_handoff["all_downhill_across_catalysts"],
        "unique_best_catalyst_identified": skill_handoff["unique_best_catalyst_identified"],
        "skill_handoff": skill_handoff,
        "results": evaluated,
        "competing_reaction_summary": evaluate_competing_reactions(input_data, evaluated),
        "llm_guidance": llm_guidance_payload(),
        "warnings": warnings,
        "input_mode": input_record.get("type", "unknown"),
        "input_record": input_record,
    }
    if data["values"] is None:
        data.pop("values")
    if input_data.get("include_markdown_report") or input_data.get("report_path"):
        data["markdown_report"] = markdown_report(data)
    return data


def run(input_data: dict, context: dict | None = None) -> dict:
    """Evaluate supplied energies; missing optional experimental context is not failure."""
    result = standard_output()
    try:
        data = evaluate_energy_table(input_data, context)
        if "experiment_context" in input_data:
            if not isinstance(input_data["experiment_context"], dict):
                raise TypeError("experiment_context must be structured evidence")
            data["experiment_context"] = input_data["experiment_context"]
        result["data"] = data
        result["provenance"]["inputs"].append(data["input_record"])
        handoff = data["skill_handoff"]
        if handoff.get("triggered"):
            result["status"] = "partial"
            result["next_action"] = {"recommendation": "invoke_skill",
                **{k: handoff.get(k) for k in ("target_skill", "target_skill_path", "invocation",
                    "condition", "reason", "handoff_payload", "invocation_strategy")}}
        elif data["warnings"]:
            result["status"] = "partial"
            result["next_action"] = {"recommendation": "continue", "reason": "Review numerical warnings"}
        if input_data.get("include_markdown_report") or input_data.get("report_path"):
            data["markdown_report"] = markdown_report(data)
        if input_data.get("report_path"):
            path = resolve_path(input_data["report_path"], context)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data["markdown_report"], encoding="utf-8")
            artifact = {"type": "markdown_report", "path": str(path)}
            result["artifacts"].append(artifact)
            result["provenance"]["generated_files"].append(artifact)
    except Exception as exc:
        result.update(status="failure", errors=[{"type": type(exc).__name__, "message": str(exc)}],
                      next_action={"recommendation": "review_input", "reason": str(exc)})
    return result
