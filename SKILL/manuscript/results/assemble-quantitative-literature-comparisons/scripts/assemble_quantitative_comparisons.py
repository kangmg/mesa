#!/usr/bin/env python3
"""Assemble domain-neutral experimental and prior-study manuscript comparisons."""

from __future__ import annotations

import sys as _mesa_sys
from pathlib import Path as _MesaPath
_mesa_sys.path.insert(0, str(next(p for p in _MesaPath(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from mesa_io import (read_json_1 as read_json)

import argparse
import copy
import json
from collections import deque
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 2
CLASSIFICATIONS = {"direct", "contextual", "incompatible"}
ALIGNMENT_CLASSIFICATIONS = {
    "direct",
    "trend_consistent",
    "partial",
    "contradictory",
    "unsupported",
}
RULE_ACTIONS = {"ignore", "contextual", "incompatible"}
OPERATIONS = {"difference", "ratio", "percent_difference", "range_relation"}
DIRECTION_MODES = {
    "none",
    "higher_is_favorable",
    "lower_is_favorable",
    "target_is_favorable",
}
MISSING = object()




def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=False) + "\n",
        encoding="utf-8",
    )


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def compact(value: Any) -> str:
    return " ".join(str(value or "").split())


def resolve_semantic_id(raw: str, aliases: dict[str, str]) -> str:
    current = raw
    seen: set[str] = set()
    while current in aliases:
        if current in seen:
            chain = " -> ".join(sorted(seen | {current}))
            raise ValueError(f"semantic_aliases contains a cycle: {chain}")
        seen.add(current)
        current = aliases[current]
    return current


def validate_quantity(quantity: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(quantity, dict):
        return ["quantity must be an object"]
    unit = quantity.get("unit")
    if not isinstance(unit, str) or not unit.strip():
        errors.append("quantity.unit must be a non-empty string")
    scalar = "value" in quantity
    interval = "lower" in quantity or "upper" in quantity
    if scalar == interval:
        errors.append("quantity must contain either value or both lower and upper")
    elif scalar:
        if not is_number(quantity.get("value")):
            errors.append("quantity.value must be numeric")
    else:
        if not is_number(quantity.get("lower")) or not is_number(quantity.get("upper")):
            errors.append("quantity.lower and quantity.upper must be numeric")
        elif quantity["lower"] > quantity["upper"]:
            errors.append("quantity.lower must not exceed quantity.upper")
    if "uncertainty" in quantity and (
        not is_number(quantity["uncertainty"]) or quantity["uncertainty"] < 0
    ):
        errors.append("quantity.uncertainty must be a non-negative number")
    return errors


def nonempty_string_list(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(compact(item) for item in value)


def validate_experimental_evidence(payload: dict[str, Any]) -> dict[str, Any]:
    experimental = payload.get("experimental_input")
    if experimental is None and not payload.get("experimental_alignment"):
        if any(isinstance(r, dict) and r.get("source_role") == "experimental_input"
               for r in payload.get("records", [])):
            raise ValueError("Experimental records require experimental_input provenance")
        return {"experimental_input": {"source_ref": None, "observations": []},
                "experimental_alignment": [], "observation_ids": []}
    if not isinstance(experimental, dict):
        raise ValueError("experimental_input must be an object")
    if not compact(experimental.get("source_ref")):
        raise ValueError("experimental_input.source_ref is required")
    observations = experimental.get("observations")
    if not isinstance(observations, list) or not observations:
        raise ValueError("experimental_input.observations must be a non-empty list")
    observation_ids: set[str] = set()
    for index, observation in enumerate(observations):
        if not isinstance(observation, dict):
            raise ValueError(f"experimental_input.observations[{index}] must be an object")
        observation_id = compact(observation.get("id"))
        if not observation_id:
            raise ValueError(f"experimental_input.observations[{index}].id is required")
        if observation_id in observation_ids:
            raise ValueError(f"Duplicate experimental observation id: {observation_id}")
        observation_ids.add(observation_id)
        for field in ("statement", "locator", "evidence_type"):
            if not compact(observation.get(field)):
                raise ValueError(
                    f"experimental_input.observations[{index}].{field} is required"
                )
        if "quantity" in observation:
            errors = validate_quantity(observation["quantity"])
            if errors:
                raise ValueError(
                    f"experimental_input.observations[{index}].quantity: "
                    + "; ".join(errors)
                )

    alignments = payload.get("experimental_alignment")
    if not isinstance(alignments, list) or not alignments:
        raise ValueError("experimental_alignment must be a non-empty list")
    alignment_ids: set[str] = set()
    validated_alignments: list[dict[str, Any]] = []
    for index, alignment in enumerate(alignments):
        if not isinstance(alignment, dict):
            raise ValueError(f"experimental_alignment[{index}] must be an object")
        alignment_id = compact(alignment.get("id"))
        if not alignment_id:
            raise ValueError(f"experimental_alignment[{index}].id is required")
        if alignment_id in alignment_ids:
            raise ValueError(f"Duplicate experimental alignment id: {alignment_id}")
        alignment_ids.add(alignment_id)
        linked = alignment.get("input_observation_ids")
        if not nonempty_string_list(linked):
            raise ValueError(
                f"experimental_alignment[{index}].input_observation_ids must be non-empty"
            )
        unknown = sorted(set(linked) - observation_ids)
        if unknown:
            raise ValueError(
                f"experimental_alignment[{index}] references unknown observations: {unknown}"
            )
        if not nonempty_string_list(alignment.get("present_evidence_refs")):
            raise ValueError(
                f"experimental_alignment[{index}].present_evidence_refs must be non-empty"
            )
        classification = alignment.get("classification")
        if classification not in ALIGNMENT_CLASSIFICATIONS:
            raise ValueError(
                f"experimental_alignment[{index}].classification must use "
                f"{sorted(ALIGNMENT_CLASSIFICATIONS)}"
            )
        for field in ("statement", "basis"):
            if not compact(alignment.get(field)):
                raise ValueError(f"experimental_alignment[{index}].{field} is required")
        limitations = alignment.get("limitations", [])
        if not isinstance(limitations, list) or any(not compact(item) for item in limitations):
            raise ValueError(
                f"experimental_alignment[{index}].limitations must be a list of strings"
            )
        if classification in {"partial", "contradictory", "unsupported"} and not limitations:
            raise ValueError(
                f"experimental_alignment[{index}] requires a limitation for {classification}"
            )
        item = copy.deepcopy(alignment)
        item["claim_permissions"] = {
            "manuscript_eligible": classification != "unsupported",
            "direct_validation_language": classification == "direct",
            "trend_consistency_language": classification == "trend_consistent",
            "requires_partial_disclosure": classification == "partial",
            "requires_contradiction_disclosure": classification == "contradictory",
        }
        validated_alignments.append(item)
    return {
        "experimental_input": copy.deepcopy(experimental),
        "experimental_alignment": validated_alignments,
        "observation_ids": sorted(observation_ids),
    }


def validate_literature_search(payload: dict[str, Any]) -> dict[str, Any]:
    search = payload.get("literature_search")
    if search is None:
        # Reusing supplied evidence is not a new search. Record that distinction.
        keys = sorted({r["provenance"]["citation_key"] for r in payload.get("records", [])
                       if isinstance(r, dict) and r.get("source_role") == "literature"
                       and not record_errors(r)})
        return {"performed": False, "searched_at": None, "topic_basis": "provided records",
                "queries": [], "cutoff": {"mode": "not_searched"}, "selection_rules": [],
                "sources": [], "excluded_sources": [], "no_eligible_sources_reason": "",
                "citation_keys": keys}
    if not isinstance(search, dict):
        raise ValueError("literature_search must be an object")
    if search.get("performed") is not True:
        raise ValueError("literature_search.performed must be true")
    for field in ("searched_at", "topic_basis"):
        if not compact(search.get(field)):
            raise ValueError(f"literature_search.{field} is required")
    if not nonempty_string_list(search.get("queries")):
        raise ValueError("literature_search.queries must be a non-empty string list")
    if not nonempty_string_list(search.get("selection_rules")):
        raise ValueError("literature_search.selection_rules must be a non-empty string list")
    cutoff = search.get("cutoff")
    if not isinstance(cutoff, dict) or not compact(cutoff.get("mode")):
        raise ValueError("literature_search.cutoff with a mode is required")
    if cutoff.get("mode") != "none" and not compact(cutoff.get("date")):
        raise ValueError("literature_search.cutoff.date is required unless mode is none")
    sources = search.get("sources")
    if not isinstance(sources, list):
        raise ValueError("literature_search.sources must be a list")
    if not sources and not compact(search.get("no_eligible_sources_reason")):
        raise ValueError(
            "literature_search.no_eligible_sources_reason is required when sources is empty"
        )
    citation_keys: set[str] = set()
    for index, source in enumerate(sources):
        if not isinstance(source, dict):
            raise ValueError(f"literature_search.sources[{index}] must be an object")
        for field in ("citation_key", "title", "url", "locator", "inclusion_reason"):
            if not compact(source.get(field)):
                raise ValueError(f"literature_search.sources[{index}].{field} is required")
        if not isinstance(source.get("year"), int):
            raise ValueError(f"literature_search.sources[{index}].year must be an integer")
        citation_key = str(source["citation_key"])
        if citation_key in citation_keys:
            raise ValueError(f"Duplicate literature-search citation key: {citation_key}")
        citation_keys.add(citation_key)
        findings = source.get("findings")
        if not isinstance(findings, list) or not findings:
            raise ValueError(
                f"literature_search.sources[{index}].findings must be non-empty"
            )
        for finding_index, finding in enumerate(findings):
            if not isinstance(finding, dict):
                raise ValueError(
                    f"literature_search.sources[{index}].findings[{finding_index}] must be an object"
                )
            for field in ("statement", "comparison_boundary"):
                if not compact(finding.get(field)):
                    raise ValueError(
                        f"literature_search.sources[{index}].findings[{finding_index}].{field} is required"
                    )
            if "quantity" in finding:
                errors = validate_quantity(finding["quantity"])
                if errors:
                    raise ValueError(
                        f"literature_search.sources[{index}].findings[{finding_index}].quantity: "
                        + "; ".join(errors)
                    )
    return {
        "performed": True,
        "searched_at": search["searched_at"],
        "topic_basis": search["topic_basis"],
        "queries": copy.deepcopy(search["queries"]),
        "cutoff": copy.deepcopy(cutoff),
        "selection_rules": copy.deepcopy(search["selection_rules"]),
        "sources": copy.deepcopy(sources),
        "excluded_sources": copy.deepcopy(search.get("excluded_sources", [])),
        "no_eligible_sources_reason": search.get("no_eligible_sources_reason", ""),
        "citation_keys": sorted(citation_keys),
    }


def record_errors(record: Any) -> list[str]:
    if not isinstance(record, dict):
        return ["record must be an object"]
    errors: list[str] = []
    if not compact(record.get("id")):
        errors.append("id is required")
    if record.get("source_role") not in {
        "present_work",
        "experimental_input",
        "literature",
    }:
        errors.append(
            "source_role must be present_work, experimental_input, or literature"
        )
    metric = record.get("metric")
    if not isinstance(metric, dict) or not compact(metric.get("semantic_id")):
        errors.append("metric.semantic_id is required")
    errors.extend(validate_quantity(record.get("quantity")))
    provenance = record.get("provenance")
    if not isinstance(provenance, dict):
        errors.append("provenance must be an object")
    elif record.get("source_role") == "present_work":
        if not compact(provenance.get("source_ref")):
            errors.append("present_work provenance.source_ref is required")
    elif record.get("source_role") == "literature":
        if not compact(provenance.get("citation_key")):
            errors.append("literature provenance.citation_key is required")
        if not compact(provenance.get("locator")):
            errors.append("literature provenance.locator is required")
    elif record.get("source_role") == "experimental_input":
        if not compact(provenance.get("source_ref")):
            errors.append("experimental_input provenance.source_ref is required")
        if not compact(provenance.get("locator")):
            errors.append("experimental_input provenance.locator is required")
        if not compact(provenance.get("input_observation_id")):
            errors.append("experimental_input provenance.input_observation_id is required")
    return errors


def get_path(record: dict[str, Any], path: str) -> Any:
    current: Any = record
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return MISSING
        current = current[part]
    return current


def values_equal(left: Any, right: Any, tolerance: float | None) -> bool:
    if tolerance is not None and is_number(left) and is_number(right):
        return abs(float(left) - float(right)) <= tolerance
    return left == right


class UnitConverter:
    def __init__(self, conversions: list[dict[str, Any]]) -> None:
        self.graph: dict[str, list[tuple[str, float, float]]] = {}
        for index, conversion in enumerate(conversions):
            if not isinstance(conversion, dict):
                raise ValueError(f"unit_conversions[{index}] must be an object")
            source = compact(conversion.get("from"))
            target = compact(conversion.get("to"))
            scale = conversion.get("scale")
            offset = conversion.get("offset", 0.0)
            if not source or not target:
                raise ValueError(f"unit_conversions[{index}] requires from and to")
            if not is_number(scale) or float(scale) == 0:
                raise ValueError(f"unit_conversions[{index}].scale must be non-zero")
            if not is_number(offset):
                raise ValueError(f"unit_conversions[{index}].offset must be numeric")
            scale_f = float(scale)
            offset_f = float(offset)
            self.graph.setdefault(source, []).append((target, scale_f, offset_f))
            self.graph.setdefault(target, []).append(
                (source, 1.0 / scale_f, -offset_f / scale_f)
            )

    def transform(self, source: str, target: str) -> tuple[float, float, list[str]] | None:
        if source == target:
            return 1.0, 0.0, [source]
        queue: deque[tuple[str, float, float, list[str]]] = deque(
            [(source, 1.0, 0.0, [source])]
        )
        visited = {source}
        while queue:
            unit, accumulated_scale, accumulated_offset, path = queue.popleft()
            for next_unit, edge_scale, edge_offset in self.graph.get(unit, []):
                if next_unit in visited:
                    continue
                next_scale = edge_scale * accumulated_scale
                next_offset = edge_scale * accumulated_offset + edge_offset
                next_path = path + [next_unit]
                if next_unit == target:
                    return next_scale, next_offset, next_path
                visited.add(next_unit)
                queue.append((next_unit, next_scale, next_offset, next_path))
        return None

    def normalize(self, quantity: dict[str, Any], target_unit: str) -> dict[str, Any] | None:
        source_unit = str(quantity["unit"])
        transform = self.transform(source_unit, target_unit)
        if transform is None:
            return None
        scale, offset, path = transform
        normalized: dict[str, Any] = {
            "kind": "scalar" if "value" in quantity else "interval",
            "unit": target_unit,
            "source_unit": source_unit,
            "conversion_path": path,
        }
        if "value" in quantity:
            normalized["value"] = scale * float(quantity["value"]) + offset
        else:
            values = [
                scale * float(quantity["lower"]) + offset,
                scale * float(quantity["upper"]) + offset,
            ]
            normalized["lower"], normalized["upper"] = min(values), max(values)
        if "uncertainty" in quantity:
            normalized["uncertainty"] = abs(scale) * float(quantity["uncertainty"])
        return normalized


def validate_policy(policy: Any, index: int) -> None:
    if not isinstance(policy, dict):
        raise ValueError(f"metric_policies[{index}] must be an object")
    if not compact(policy.get("semantic_id")):
        raise ValueError(f"metric_policies[{index}].semantic_id is required")
    if "canonical_unit" in policy and not compact(policy.get("canonical_unit")):
        raise ValueError(f"metric_policies[{index}].canonical_unit must be non-empty")
    if "comparability_scope_confirmed" in policy and not isinstance(
        policy["comparability_scope_confirmed"], bool
    ):
        raise ValueError(
            f"metric_policies[{index}].comparability_scope_confirmed must be boolean"
        )
    operations = policy.get("operations", [])
    if not isinstance(operations, list) or any(item not in OPERATIONS for item in operations):
        raise ValueError(
            f"metric_policies[{index}].operations must use {sorted(OPERATIONS)}"
        )
    rules = policy.get("field_rules", [])
    if not isinstance(rules, list):
        raise ValueError(f"metric_policies[{index}].field_rules must be a list")
    for rule_index, rule in enumerate(rules):
        if not isinstance(rule, dict) or not compact(rule.get("path")):
            raise ValueError(
                f"metric_policies[{index}].field_rules[{rule_index}].path is required"
            )
        for key in ("on_difference", "on_missing"):
            if rule.get(key, "contextual") not in RULE_ACTIONS:
                raise ValueError(
                    f"metric_policies[{index}].field_rules[{rule_index}].{key} "
                    f"must use {sorted(RULE_ACTIONS)}"
                )
        tolerance = rule.get("numeric_tolerance")
        if tolerance is not None and (not is_number(tolerance) or tolerance < 0):
            raise ValueError(
                f"metric_policies[{index}].field_rules[{rule_index}].numeric_tolerance "
                "must be non-negative"
            )
    directionality = policy.get("directionality", {"mode": "none"})
    if not isinstance(directionality, dict):
        raise ValueError(f"metric_policies[{index}].directionality must be an object")
    mode = directionality.get("mode", "none")
    if mode not in DIRECTION_MODES:
        raise ValueError(
            f"metric_policies[{index}].directionality.mode must use {sorted(DIRECTION_MODES)}"
        )
    equality_tolerance = directionality.get("equality_tolerance", 0.0)
    if not is_number(equality_tolerance) or equality_tolerance < 0:
        raise ValueError(
            f"metric_policies[{index}].directionality.equality_tolerance must be non-negative"
        )
    if mode == "target_is_favorable" and not is_number(directionality.get("target_value")):
        raise ValueError(
            f"metric_policies[{index}].directionality.target_value is required for target mode"
        )


def interval(quantity: dict[str, Any]) -> tuple[float, float]:
    if quantity["kind"] == "scalar":
        value = float(quantity["value"])
        return value, value
    return float(quantity["lower"]), float(quantity["upper"])


def compute_operations(
    present: dict[str, Any],
    target: dict[str, Any],
    requested: list[str],
) -> tuple[dict[str, Any], list[str]]:
    computed: dict[str, Any] = {}
    unavailable: list[str] = []
    both_scalar = present["kind"] == target["kind"] == "scalar"
    if "difference" in requested:
        if both_scalar:
            computed["difference_present_minus_target"] = (
                float(present["value"]) - float(target["value"])
            )
        else:
            unavailable.append("difference_requires_two_scalars")
    if "ratio" in requested:
        if both_scalar and float(target["value"]) != 0:
            computed["ratio_present_to_target"] = (
                float(present["value"]) / float(target["value"])
            )
        else:
            unavailable.append("ratio_requires_two_scalars_and_nonzero_target")
    if "percent_difference" in requested:
        if both_scalar and float(target["value"]) != 0:
            computed["percent_difference_from_target"] = 100.0 * (
                float(present["value"]) - float(target["value"])
            ) / abs(float(target["value"]))
        else:
            unavailable.append(
                "percent_difference_requires_two_scalars_and_nonzero_target"
            )
    if "range_relation" in requested:
        present_low, present_high = interval(present)
        target_low, target_high = interval(target)
        if present_high < target_low:
            relation = "present_below_target"
        elif present_low > target_high:
            relation = "present_above_target"
        elif present_low == target_low and present_high == target_high:
            relation = "equal_intervals"
        else:
            relation = "overlapping_intervals"
        computed["range_relation"] = relation
    return computed, unavailable


def directional_assessment(
    present: dict[str, Any],
    target: dict[str, Any],
    directionality: dict[str, Any],
) -> dict[str, Any] | None:
    if present["kind"] != "scalar" or target["kind"] != "scalar":
        return None
    mode = directionality.get("mode", "none")
    if mode == "none":
        return None
    present_value = float(present["value"])
    target_value = float(target["value"])
    tolerance = float(directionality.get("equality_tolerance", 0.0))
    if mode == "target_is_favorable":
        favorable_target = float(directionality["target_value"])
        present_score = abs(present_value - favorable_target)
        target_score = abs(target_value - favorable_target)
        delta = target_score - present_score
    else:
        delta = present_value - target_value
        if mode == "lower_is_favorable":
            delta = -delta
    if abs(delta) <= tolerance:
        favorability = "equivalent_within_tolerance"
    elif delta > 0:
        favorability = "present_favorable"
    else:
        favorability = "target_favorable"
    return {"mode": mode, "favorability": favorability, "tolerance": tolerance}


def pair_comparison(
    present: dict[str, Any],
    target: dict[str, Any],
    policy: dict[str, Any] | None,
    converter: UnitConverter,
) -> dict[str, Any]:
    pair_id = f"{present['id']}__vs__{target['id']}"
    reasons: list[str] = []
    field_audit: list[dict[str, Any]] = []
    canonical_unit = (
        compact(policy.get("canonical_unit")) if policy else ""
    ) or str(present["quantity"]["unit"])
    present_normalized = converter.normalize(present["quantity"], canonical_unit)
    target_normalized = converter.normalize(target["quantity"], canonical_unit)
    if present_normalized is None or target_normalized is None:
        classification = "incompatible"
        reasons.append("unit_conversion_unavailable")
    else:
        classification = "direct"
        if policy is None:
            classification = "contextual"
            reasons.append("metric_policy_missing")
        else:
            rules = policy.get("field_rules", [])
            if not policy.get("allow_direct", False):
                classification = "contextual"
                reasons.append("direct_comparison_disabled")
            if not rules:
                classification = "contextual"
                reasons.append("direct_policy_has_no_field_rules")
            if not policy.get("comparability_scope_confirmed", False):
                classification = "contextual"
                reasons.append("comparability_scope_not_confirmed")
            for rule in rules:
                path = str(rule["path"])
                present_value = get_path(present, path)
                target_value = get_path(target, path)
                if present_value is MISSING or target_value is MISSING:
                    outcome = rule.get("on_missing", "contextual")
                    match = None
                else:
                    tolerance = rule.get("numeric_tolerance")
                    match = values_equal(present_value, target_value, tolerance)
                    outcome = "match" if match else rule.get("on_difference", "contextual")
                audit = {
                    "path": path,
                    "present": None if present_value is MISSING else present_value,
                    "target": None if target_value is MISSING else target_value,
                    "match": match,
                    "outcome": outcome,
                }
                if "numeric_tolerance" in rule:
                    audit["numeric_tolerance"] = rule["numeric_tolerance"]
                field_audit.append(audit)
                if outcome == "incompatible":
                    classification = "incompatible"
                    reasons.append(f"field_incompatible:{path}")
                elif outcome == "contextual" and classification != "incompatible":
                    classification = "contextual"
                    reasons.append(f"field_contextual:{path}")
    if classification not in CLASSIFICATIONS:
        raise AssertionError(f"Unexpected classification: {classification}")

    computed: dict[str, Any] = {}
    unavailable_operations: list[str] = []
    direction: dict[str, Any] | None = None
    if classification == "direct" and present_normalized and target_normalized:
        computed, unavailable_operations = compute_operations(
            present_normalized,
            target_normalized,
            list(policy.get("operations", [])) if policy else [],
        )
        direction = directional_assessment(
            present_normalized,
            target_normalized,
            policy.get("directionality", {"mode": "none"}) if policy else {"mode": "none"},
        )

    contextual_policy_complete = bool(
        classification == "contextual"
        and policy is not None
        and policy.get("field_rules")
        and policy.get("comparability_scope_confirmed", False)
        and present_normalized is not None
        and target_normalized is not None
        and any(reason.startswith("field_contextual:") for reason in reasons)
    )
    manuscript_eligible = classification == "direct" or contextual_policy_complete
    claim_permissions = {
        "manuscript_eligible": manuscript_eligible,
        "side_by_side_values": manuscript_eligible,
        "arithmetic_difference": classification == "direct"
        and "difference_present_minus_target" in computed,
        "ratio": classification == "direct" and "ratio_present_to_target" in computed,
        "percent_difference": classification == "direct"
        and "percent_difference_from_target" in computed,
        "range_relation": classification == "direct" and "range_relation" in computed,
        "directional_language": classification == "direct" and direction is not None,
        "requires_condition_disclosure": contextual_policy_complete,
    }
    return {
        "pair_id": pair_id,
        "metric_semantic_id": present["metric"]["semantic_id_resolved"],
        "classification": classification,
        "reasons": sorted(set(reasons)),
        "present_record_id": present["id"],
        "target_role": target["source_role"],
        "target_record_id": target["id"],
        "canonical_unit": canonical_unit,
        "present_quantity": present_normalized,
        "target_quantity": target_normalized,
        "field_audit": field_audit,
        "computed_operations": computed,
        "unavailable_operations": unavailable_operations,
        "directional_assessment": direction,
        "claim_permissions": claim_permissions,
        "target_provenance": target["provenance"],
        "present_provenance": present["provenance"],
    }


def writer_entry(pair: dict[str, Any], records_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    present = records_by_id[pair["present_record_id"]]
    target = records_by_id[pair["target_record_id"]]
    entry = {
        "comparison_id": pair["pair_id"],
        "classification": pair["classification"],
        "target_role": pair["target_role"],
        "metric": {
            "semantic_id": pair["metric_semantic_id"],
            "label": present.get("metric", {}).get("label")
            or target.get("metric", {}).get("label", ""),
        },
        "present_work": {
            "quantity": pair["present_quantity"],
            "entity": present.get("entity", {}),
            "conditions": present.get("conditions", {}),
            "reference_basis": present.get("reference_basis", {}),
            "normalization_basis": present.get("normalization_basis", {}),
            "method": present.get("method", {}),
        },
        "computed_operations": pair["computed_operations"],
        "directional_assessment": pair["directional_assessment"],
        "claim_permissions": pair["claim_permissions"],
        "comparison_reasons": pair["reasons"],
    }
    target_payload = {
        "quantity": pair["target_quantity"],
        "entity": target.get("entity", {}),
        "conditions": target.get("conditions", {}),
        "reference_basis": target.get("reference_basis", {}),
        "normalization_basis": target.get("normalization_basis", {}),
        "method": target.get("method", {}),
        "locator": target["provenance"]["locator"],
    }
    if pair["target_role"] == "literature":
        target_payload["citation_key"] = target["provenance"]["citation_key"]
        entry["literature"] = target_payload
    else:
        target_payload["source_ref"] = target["provenance"]["source_ref"]
        target_payload["input_observation_id"] = target["provenance"][
            "input_observation_id"
        ]
        entry["experimental_input"] = target_payload
    return entry


def write_summary(path: Path, payload: dict[str, Any]) -> None:
    summary = payload["summary"]
    lines = [
        "# Experimental and Prior-Study Comparison Summary",
        "",
        f"- Accepted present-work records: {summary['accepted_present_work_records']}",
        f"- Accepted experimental-input records: {summary['accepted_experimental_input_records']}",
        f"- Accepted literature records: {summary['accepted_literature_records']}",
        f"- Experimental alignments: {summary['experimental_alignments']}",
        f"- Web-search sources retained: {summary['web_sources_found']}",
        f"- Excluded records: {summary['excluded_records']}",
        f"- Direct comparisons: {summary['direct_comparisons']}",
        f"- Contextual comparisons: {summary['contextual_comparisons']}",
        f"- Incompatible comparisons: {summary['incompatible_comparisons']}",
        f"- Unmatched target metric groups: {summary['unmatched_metric_groups']}",
        "",
        "## Pair Decisions",
        "",
    ]
    for pair in payload["comparisons"]:
        reasons = ", ".join(pair["reasons"]) or "all declared rules passed"
        lines.append(
            f"- `{pair['pair_id']}`: **{pair['classification']}** — {reasons}"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def assemble(input_path: Path, outdir: Path, results_digest_path: Path | None, debug=False) -> dict[str, Any]:
    payload = read_json(input_path)
    if not isinstance(payload, dict) or payload.get("schema_version") not in (1, SCHEMA_VERSION):
        raise ValueError(f"Input schema_version must be 1 or {SCHEMA_VERSION}")
    if not isinstance(payload.get("records"), list):
        raise ValueError("records must be a list")
    results_digest = read_json(results_digest_path) if results_digest_path is not None else None
    if results_digest_path is not None and not isinstance(results_digest, dict):
        raise ValueError("results digest must contain a JSON object")
    experimental_evidence = validate_experimental_evidence(payload)
    literature_search = validate_literature_search(payload)
    observation_ids = set(experimental_evidence["observation_ids"])
    searched_citation_keys = set(literature_search["citation_keys"])
    records = payload.get("records")
    if not isinstance(records, list):
        raise ValueError("records must be a list")
    aliases = payload.get("semantic_aliases", {})
    if not isinstance(aliases, dict) or any(
        not isinstance(key, str) or not isinstance(value, str)
        for key, value in aliases.items()
    ):
        raise ValueError("semantic_aliases must map strings to strings")
    for alias in aliases:
        resolve_semantic_id(alias, aliases)

    policies_raw = payload.get("metric_policies", [])
    if not isinstance(policies_raw, list):
        raise ValueError("metric_policies must be a list")
    policies: dict[str, dict[str, Any]] = {}
    for index, policy in enumerate(policies_raw):
        validate_policy(policy, index)
        semantic_id = resolve_semantic_id(str(policy["semantic_id"]), aliases)
        if semantic_id in policies:
            raise ValueError(f"Duplicate metric policy for {semantic_id}")
        normalized_policy = copy.deepcopy(policy)
        normalized_policy["semantic_id"] = semantic_id
        policies[semantic_id] = normalized_policy

    conversions = payload.get("unit_conversions", [])
    if not isinstance(conversions, list):
        raise ValueError("unit_conversions must be a list")
    converter = UnitConverter(conversions)

    accepted: list[dict[str, Any]] = []
    excluded_records: list[dict[str, Any]] = []
    ids: set[str] = set()
    for index, raw_record in enumerate(records):
        errors = record_errors(raw_record)
        record_id = compact(raw_record.get("id")) if isinstance(raw_record, dict) else ""
        if record_id and record_id in ids:
            errors.append("id must be unique")
        if record_id:
            ids.add(record_id)
        if isinstance(raw_record, dict) and raw_record.get("status", "accepted") != "accepted":
            errors.append("record status is not accepted")
        if errors:
            excluded_records.append(
                {"record_index": index, "record_id": record_id or None, "reasons": errors}
            )
            continue
        record = copy.deepcopy(raw_record)
        semantic_raw = str(record["metric"]["semantic_id"])
        record["metric"]["semantic_id_resolved"] = resolve_semantic_id(
            semantic_raw, aliases
        )
        accepted.append(record)

    if not any(record["source_role"] == "present_work" for record in accepted):
        raise ValueError("At least one accepted present_work record is required")
    provenance_errors: list[str] = []
    for record in accepted:
        provenance = record["provenance"]
        if record["source_role"] == "experimental_input":
            observation_id = provenance["input_observation_id"]
            if observation_id not in observation_ids:
                provenance_errors.append(
                    f"{record['id']}: unknown experimental observation {observation_id}"
                )
        elif record["source_role"] == "literature":
            citation_key = provenance["citation_key"]
            if citation_key not in searched_citation_keys:
                provenance_errors.append(
                    f"{record['id']}: citation key {citation_key} was not retained by literature_search"
                )
    if provenance_errors:
        raise ValueError("Evidence acquisition linkage failed: " + "; ".join(provenance_errors))

    present_records = sorted(
        (record for record in accepted if record["source_role"] == "present_work"),
        key=lambda item: item["id"],
    )
    experimental_records = sorted(
        (record for record in accepted if record["source_role"] == "experimental_input"),
        key=lambda item: item["id"],
    )
    literature_records = sorted(
        (record for record in accepted if record["source_role"] == "literature"),
        key=lambda item: item["id"],
    )
    present_by_metric: dict[str, list[dict[str, Any]]] = {}
    targets_by_metric: dict[str, list[dict[str, Any]]] = {}
    for record in present_records:
        present_by_metric.setdefault(record["metric"]["semantic_id_resolved"], []).append(record)
    for record in experimental_records + literature_records:
        targets_by_metric.setdefault(record["metric"]["semantic_id_resolved"], []).append(record)

    comparisons: list[dict[str, Any]] = []
    all_metrics = sorted(set(present_by_metric) | set(targets_by_metric))
    unmatched_metric_groups: list[dict[str, Any]] = []
    for semantic_id in all_metrics:
        current_group = present_by_metric.get(semantic_id, [])
        target_group = targets_by_metric.get(semantic_id, [])
        if not current_group or not target_group:
            unmatched_metric_groups.append(
                {
                    "metric_semantic_id": semantic_id,
                    "present_record_ids": [item["id"] for item in current_group],
                    "experimental_input_record_ids": [
                        item["id"]
                        for item in target_group
                        if item["source_role"] == "experimental_input"
                    ],
                    "literature_record_ids": [
                        item["id"]
                        for item in target_group
                        if item["source_role"] == "literature"
                    ],
                }
            )
            continue
        for present in current_group:
            for target in target_group:
                comparisons.append(
                    pair_comparison(
                        present,
                        target,
                        policies.get(semantic_id),
                        converter,
                    )
                )
    comparisons.sort(key=lambda item: item["pair_id"])
    counts = {
        classification: sum(
            1 for comparison in comparisons if comparison["classification"] == classification
        )
        for classification in sorted(CLASSIFICATIONS)
    }
    role_counts = {
        role: {
            classification: sum(
                1
                for comparison in comparisons
                if comparison["target_role"] == role
                and comparison["classification"] == classification
            )
            for classification in sorted(CLASSIFICATIONS)
        }
        for role in ("experimental_input", "literature")
    }
    summary = {
        "accepted_present_work_records": len(present_records),
        "accepted_experimental_input_records": len(experimental_records),
        "accepted_literature_records": len(literature_records),
        "experimental_alignments": len(
            experimental_evidence["experimental_alignment"]
        ),
        "web_sources_found": len(literature_search["sources"]),
        "excluded_records": len(excluded_records),
        "direct_comparisons": counts["direct"],
        "contextual_comparisons": counts["contextual"],
        "incompatible_comparisons": counts["incompatible"],
        "comparisons_by_target_role": role_counts,
        "unmatched_metric_groups": len(unmatched_metric_groups),
    }
    matrix = {
        "schema_version": SCHEMA_VERSION,
        "assembler": "experimental-and-prior-study-comparison-assembler",
        "source_input": str(input_path),
        "evidence_acquisition": {
            "experimental_source_ref": experimental_evidence[
                "experimental_input"
            ]["source_ref"],
            "literature_search_performed": literature_search["performed"],
            "literature_search_timestamp": literature_search["searched_at"],
            "literature_search_cutoff": literature_search["cutoff"],
        },
        "summary": summary,
        "comparisons": comparisons,
        "unmatched_metric_groups": unmatched_metric_groups,
    }
    records_by_id = {record["id"]: record for record in accepted}
    direct_entries = [
        writer_entry(pair, records_by_id)
        for pair in comparisons
        if pair["classification"] == "direct"
    ]
    contextual_entries = [
        writer_entry(pair, records_by_id)
        for pair in comparisons
        if pair["classification"] == "contextual"
        and pair["claim_permissions"]["manuscript_eligible"]
    ]
    experimental_direct_entries = [
        entry for entry in direct_entries if entry["target_role"] == "experimental_input"
    ]
    experimental_contextual_entries = [
        entry
        for entry in contextual_entries
        if entry["target_role"] == "experimental_input"
    ]
    literature_direct_entries = [
        entry for entry in direct_entries if entry["target_role"] == "literature"
    ]
    literature_contextual_entries = [
        entry for entry in contextual_entries if entry["target_role"] == "literature"
    ]
    observations_by_id = {
        item["id"]: item
        for item in experimental_evidence["experimental_input"]["observations"]
    }
    alignment_entries: list[dict[str, Any]] = []
    unsupported_alignments: list[dict[str, Any]] = []
    for alignment in experimental_evidence["experimental_alignment"]:
        item = copy.deepcopy(alignment)
        item["input_observations"] = [
            observations_by_id[observation_id]
            for observation_id in alignment["input_observation_ids"]
        ]
        if item["claim_permissions"]["manuscript_eligible"]:
            alignment_entries.append(item)
        else:
            unsupported_alignments.append(item)
    citation_keys = sorted(
        (
            {entry["literature"]["citation_key"]
             for entry in literature_direct_entries + literature_contextual_entries}
            | {source["citation_key"] for source in literature_search["sources"]}
            | {
                compact(
                    experimental_evidence["experimental_input"].get("citation_key")
                )
            }
        )
        - {""}
    )
    writer_digest = {
        "schema_version": SCHEMA_VERSION,
        "assembler": "experimental-and-prior-study-comparison-assembler",
        "writing_task": (
            "Use supplied audited comparisons and optional experimental/prior-study context. "
            "Do not imply a search was performed unless recorded."
        ),
        "writer_rules": [
            "Report arithmetic only when the corresponding claim permission is true.",
            "For contextual comparisons, report values side by side and disclose the relevant condition difference; do not calculate a difference or claim superiority.",
            "Do not use incompatible pairs or excluded records.",
            "Do not infer favorable direction when directional_language is false.",
            "Use direct experimental-validation language only for alignments that explicitly permit it.",
            "Describe trend-consistent, partial, and contradictory alignments with their declared limitations.",
            "Do not turn unsupported experimental alignments into affirmative manuscript claims.",
            "Attach the listed source citation key to every sentence using a prior-study finding or literature value.",
            "Do not expose record ids, policy fields, or audit terminology in manuscript prose.",
        ],
        "experimental_input": experimental_evidence["experimental_input"],
        "experimental_alignment": alignment_entries,
        "experimental_input_direct_comparisons": experimental_direct_entries,
        "experimental_input_contextual_comparisons": experimental_contextual_entries,
        "direct_comparisons": literature_direct_entries,
        "contextual_comparisons": literature_contextual_entries,
        "prior_study_context": literature_search["sources"],
        "literature_search": {
            key: literature_search[key]
            for key in (
                "performed",
                "searched_at",
                "topic_basis",
                "queries",
                "cutoff",
                "selection_rules",
                "no_eligible_sources_reason",
            )
        },
        "citation_keys": citation_keys,
        "summary": summary,
    }
    exclusions = {
        "schema_version": SCHEMA_VERSION,
        "source_input": str(input_path),
        "excluded_records": excluded_records,
        "incompatible_comparisons": [
            pair for pair in comparisons if pair["classification"] == "incompatible"
        ],
        "non_manuscript_contextual_comparisons": [
            pair
            for pair in comparisons
            if pair["classification"] == "contextual"
            and not pair["claim_permissions"]["manuscript_eligible"]
        ],
        "unsupported_experimental_alignments": unsupported_alignments,
        "excluded_literature_search_sources": literature_search["excluded_sources"],
        "unmatched_metric_groups": unmatched_metric_groups,
    }
    acquisition_audit = {
        "schema_version": SCHEMA_VERSION,
        "source_input": str(input_path),
        "experimental_input": experimental_evidence["experimental_input"],
        "experimental_alignment": experimental_evidence["experimental_alignment"],
        "literature_search": literature_search,
        "counts": {
            "experimental_observations": len(observation_ids),
            "experimental_alignments": len(
                experimental_evidence["experimental_alignment"]
            ),
            "literature_sources": len(literature_search["sources"]),
            "literature_sources_excluded": len(literature_search["excluded_sources"]),
        },
    }
    outdir.mkdir(parents=True, exist_ok=True)
    matrix["exclusions"] = exclusions
    matrix["acquisition_audit"] = acquisition_audit
    write_json(outdir / "comparison_matrix.json", matrix)
    if debug:
        write_json(outdir / "comparison_exclusions.json", exclusions)
        write_json(outdir / "evidence_acquisition_audit.json", acquisition_audit)
        write_summary(outdir / "comparison_summary.md", matrix)
    if results_digest_path is None or debug:
        write_json(outdir / "manuscript_comparison_digest.json", writer_digest)

    if results_digest_path is not None:
        enriched = copy.deepcopy(results_digest)
        enriched["quantitative_literature_comparisons"] = writer_digest
        enriched.setdefault("input_paths", {})[
            "quantitative_literature_comparisons"
        ] = str(outdir / "comparison_matrix.json")
        write_json(outdir / "results_writer_digest_with_comparisons.json", enriched)
    return matrix


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Path to comparison input JSON.")
    parser.add_argument("--outdir", required=True, help="Output directory.")
    parser.add_argument("--debug", action="store_true", help="Also retain legacy duplicate reports and standalone digest.")
    parser.add_argument(
        "--results-digest",
        default="",
        help="Optional results_writer_digest.json to enrich with approved comparisons.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    matrix = assemble(
        Path(args.input),
        Path(args.outdir),
        Path(args.results_digest) if args.results_digest else None,
        debug=args.debug,
    )
    print(json.dumps(matrix["summary"], indent=2))


if __name__ == "__main__":
    main()
