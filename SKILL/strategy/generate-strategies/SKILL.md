---
name: generate-strategies
description: Generate, select and revise an evidence-backed MLIP strategy queue.
---

# Generate, select and revise an evidence-backed MLIP strategy queue

Read the root workflow and `SKILL/strategy/workflow.md` when present.
Generate strategies from extracted evidence; preserve inherited references and explicit computational procedures. Select the first eligible recommended strategy using select_next_strategy.py. After outcome classification, run the bounded result-led refresh via delegate-literature-workflow, then pass the outcome to update_strategies_from_manuscript.py --result and the returned extractions via repeated --supporting-artifact. If no useful new papers are available, revise with existing evidence. No manuscript or refresh report is required. Propose only supported MLIP operations. Do not describe a descriptor trend as complete mechanistic proof.
For new plans apply the root adsorption default: at most four candidates per
slab/adsorbate, chosen from literature or targeted search, not exhaustive classes.
Keep choices in the existing strategy/recipe; no rationale or expansion report.
The protected generation prompt remains unchanged.
Revision records scope_changes in revision_context and, for a nonempty queue,
expected_evidence_gain and stop_condition in strategy_update_decision. Follow
the strategy workflow's thermodynamic verdict and stopping contract. Continue
toward positive thermodynamic support by revising negative/unresolved strategies,
while preserving their evidence and respecting user stop boundaries and blockers.

## Execution tools

Generation/revision share validation in `SKILL/_shared/strategy_contract.py`.
Generation retains its original `STRATEGY_PROMPT` and output schema; revision uses
mlip_settings rather than empty VASP setting fields. Revision preserves the
entire target_task object. Queue selection rejects duplicate/undefined IDs and
uses strategy-embedded status by default; --status-dir is a legacy-reader option,
not a requirement to create more files.
Historical delta-only revisions may supply --base-plan with the exact original
plan. Missing strategy definitions are never replaced with empty placeholder objects.

- `SKILL/strategy/generate-strategies/scripts/generate_strategies.py`
- `SKILL/strategy/select-next-strategy/scripts/select_next_strategy.py`
- `SKILL/strategy/update-strategies-from-manuscript/scripts/update_strategies_from_manuscript.py`

This skill owns the former operations: `select-next-strategy`, `update-strategies-from-manuscript`. Resolve old names through `SKILL/aliases.json`.
