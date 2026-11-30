---
name: initialize-mesa
description: Initialize an MLIP research workspace and resume the requested workflow.
---

# Initialize an MLIP research workspace and resume the requested workflow

Read the root workflow and `SKILL/init/workflow.md` when present.
Use the existing bootstrap tools only for a missing runtime. Create project_profile.md from supplied identity, sources and MLIP constraints. Setup-only requests stop after setup; research requests continue from existing artifacts without a second approval.

## Execution tools

`python DEPENDENCY/tools/mesa_env.py list --skills` lists runtime ownership.
Use `check --skill NAME` or `doctor --skill NAME` only for the runtime needed.
`install RUNTIME` and `smoke RUNTIME` print commands; `--yes` executes them.
`bootstrap` is optional for a fresh machine, not a research prerequisite.

Legacy handoff/profile/status/runtime-plan generators are retired. Do not
create initialization artifacts or require a unique active project merely to
check a runtime. Machine-specific CUDA/checkpoint choices remain explicit.
This skill owns the former operations: `initialize-project`, `start-research`. Resolve old names through `SKILL/aliases.json`.
