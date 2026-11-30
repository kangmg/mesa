# Orchestration workflow

Translate strategy procedures to immutable recipes, plan dependencies, execute
MLIP work, and retain E/C/P provenance. Read the root lightweight contract.

## Preparation

Use generate-explicit-calculation-recipe's single entry point:
```bash
python3 SKILL/orchestration/generate-explicit-calculation-recipe/scripts/prepare_recipe.py \
  --strategy project/<name>/strategy_execution/strategy_selection/selected_strategy.json \
  --out project/<name>/strategy_execution/S1_explicit_recipe
```

This runs procedure creation, source mapping, batched C classification, and E
planning. It retains separate P/C/E contracts without requiring separate agent
handoffs. Successful LLM requests are reused from one recipe-local SQLite
cache; its key includes model and complete prompt. No per-request prompt or
response dump is needed. Existing finalized recipe/plan artifacts are reused,
not overwritten. A changed strategy requires a new recipe root.

The plan is skill-neutral: dependencies, consumers, semantic inputs/outputs,
and deterministic E IDs/paths. Tool selection belongs to execution. Cycles,
uncovered recipes, incompatible shared operations, and escaping paths fail
validation.

## Execution

Use delegate-strategy-execution as the coordinator. Dispatch independent
ready E units with unique ownership, filling available worker slots subject to
CPU/GPU capacity and refilling slots as individual workers finish. The parent
excludes in-flight E/repair chains from ready results; readiness is not a lock.
Parent alone aggregates C/P records after validating terminal worker artifacts.
Sequential fallback is valid when agents or resources are unavailable.
Use fresh workers for new bounded assignments and strategies, not a persistent
pool inherited from literature preparation. New paths are P###/C###/E###;
shared E units live once at recipe-root/E###. C manifests live directly in C###.
Follow indexed paths when reading historical layouts; do not migrate live runs.

Use the existing schemas from:
- manage-execution-unit: factual E manifest, diagnosis, bounded repair;
- manage-calculation: exact terminal E sources and C outputs;
- manage-procedure: C coverage and remaining execution gaps;
- record-missing-evidence: genuinely absent required evidence after E handling.

Simple manifest writing, path checks, and aggregation require no extra LLM
API call. Invoke scientific judgment only for ambiguous diagnosis or repair.
Keep finalized records immutable and preserve the two operational-repair
limit. A scientific contract change returns to strategy revision.

Missing optional outputs do not block unrelated work. Never substitute an
unrequested proxy or mark absent required outputs completed.

VASP submission and refinement propagation are outside this MLIP-only loop.
Existing VASP artifacts may be read as clearly attributed external evidence.
No wrapper progress report, repeated startup gate, or routine call log.
