#!/usr/bin/env python3
"""Select one declared strategy in queue order without creating status ledgers."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "_shared"))
from strategy_contract import load_plan

SKIP_STATUSES = {"completed", "retired", "blocked", "superseded"}


def select(plan, statuses=None, base_plan=None):
    revised = "updated_prioritization" in plan
    key = "updated_prioritization" if revised else "prioritization"
    queue = plan.get(key, {}).get("recommended_order")
    if not isinstance(queue, list):
        raise ValueError("Missing recommended_order list")
    # Read historical queue objects, but never invent a strategy for an unknown ID.
    order = [s.get("strategy_id", s.get("id")) if isinstance(s, dict) else s for s in queue]
    if any(not isinstance(s, str) or not s for s in order) or len(set(order)) != len(order):
        raise ValueError("Queue IDs must be unique nonempty strings")
    strategies = plan.get("updated_strategies" if revised else "strategies", [])
    lookup = {}
    for strategy in strategies:
        sid = strategy.get("strategy_id")
        if not sid or sid in lookup:
            raise ValueError("Missing or duplicate strategy ID")
        lookup[sid] = strategy
    if base_plan:
        if base_plan["target_task"]["statement"] != plan["target_task"]["statement"]:
            raise ValueError("Base plan has a different target claim")
        for strategy in base_plan.get("strategies", base_plan.get("updated_strategies", [])):
            lookup.setdefault(strategy["strategy_id"], strategy)
    unknown = set(order) - lookup.keys()
    if unknown:
        raise ValueError(f"Queue refers to undefined strategies: {sorted(unknown)}")
    skipped = []
    for sid in order:
        strategy = lookup[sid]
        record = (statuses or {}).get(sid, {})
        status = record.get("status", strategy.get("status", "not_started"))
        if status in SKIP_STATUSES:
            skipped.append({"strategy_id": sid, "status": status})
            continue
        support = strategy.get("author_claim_support_if_successful", {})
        conclusion = strategy.get("conclusion", {})
        return {"status": "success", "selected_queue_key": key + ".recommended_order",
                "recommended_order": order, "skipped_strategies": skipped,
                "selected_strategy_id": sid, "selected_strategy_title": strategy.get("title"),
                "selected_strategy": strategy,
                "can_prove": support.get("maximum_supported_conclusion", strategy.get("can_prove", conclusion.get("causal_mechanism"))),
                "cannot_prove": support.get("out_of_scope", strategy.get("cannot_prove", conclusion.get("scope_or_limitations")))}
    return {"status": "no_selectable_strategy", "selected_strategy_id": None,
            "selected_strategy": None, "recommended_order": order, "skipped_strategies": skipped}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strategy-artifact", required=True, type=Path)
    parser.add_argument("--status-dir", type=Path, help="Optional existing legacy status records")
    parser.add_argument("--base-plan", type=Path, help="Explicit original plan for a legacy delta-only revision")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        statuses = {}
        if args.status_dir:
            if not args.status_dir.is_dir():
                raise ValueError("Status directory does not exist")
            for path in sorted(args.status_dir.glob("*.json")):
                record = json.loads(path.read_text())
                sid = record.get("strategy_id", path.stem)
                if sid in statuses:
                    raise ValueError(f"Duplicate status for {sid}")
                statuses[sid] = record
        result = select(load_plan(args.strategy_artifact), statuses,
                        load_plan(args.base_plan) if args.base_plan else None)
        code = 0 if result["status"] == "success" else 3
    except (ValueError, TypeError, KeyError, OSError, SyntaxError) as exc:
        result, code = {"status": "failed", "errors": [{"message": str(exc)}]}, 2
    result["source_strategy_artifact"] = str(args.strategy_artifact.resolve())
    if args.base_plan:
        result["base_strategy_artifact"] = str(args.base_plan.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
