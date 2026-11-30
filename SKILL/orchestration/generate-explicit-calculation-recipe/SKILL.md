---
name: generate-explicit-calculation-recipe
description: Prepare immutable P/C recipes and a validated E dependency plan with one resumable command.
---

# Prepare immutable P/C recipes and a validated E dependency plan with one resumable command

Read the root workflow and `SKILL/orchestration/workflow.md` when present.
Run scripts/prepare_recipe.py --strategy <selected_strategy.json> --out <recipe_root>. It creates procedures, maps source pointers, batches classification and plans dependencies. --batch-size defaults to 4. Reuse the recipe-local SQLite cache; keep finalized outputs immutable. A changed source needs a new recipe root. Validate coverage, paths and DAG dependencies; tool/backend dispatch belongs to execution.
New recipes use P###/C###/E###, with shared E### directly under the recipe root.
Before finalization, apply the root adsorption default (at most four candidates
per slab/adsorbate selected from literature/search); no extra selection report.

## Execution tools

- `SKILL/orchestration/generate-explicit-calculation-recipe/scripts/map_strategy_to_procedures.py`
- `SKILL/orchestration/generate-explicit-calculation-recipe/scripts/generate_explicit_recipe.py`
- `SKILL/orchestration/generate-explicit-calculation-recipe/scripts/classify_procedure_information.py`
- `SKILL/orchestration/generate-explicit-calculation-recipe/scripts/prepare_recipe.py`
- `SKILL/orchestration/plan-recipe-execution/scripts/plan_recipe_execution.py`

This skill owns the former operations: `plan-recipe-execution`. Resolve old names through `SKILL/aliases.json`.
