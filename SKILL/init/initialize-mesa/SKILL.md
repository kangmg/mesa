---
name: initialize-mesa
description: Check and set up MESA Lightweight runtimes and skill registration.
---

# Check and set up MESA Lightweight runtimes and skill registration

Check only the runtimes needed for the task. Use the bootstrap tools when a runtime is missing. Preview skill registration with `bash DEPENDENCY/sync_codex_skills.sh` and use `--apply` to register the tools.

## Execution tools

`python DEPENDENCY/tools/mesa_env.py list --skills` lists runtime ownership.
Use `check --skill NAME` or `doctor --skill NAME` only for the runtime needed.
`install RUNTIME` and `smoke RUNTIME` print commands; `--yes` executes them.
`bootstrap` is optional for a fresh machine, not a research prerequisite.

Use the recorded CUDA/device and checkpoint settings for UMA on the current machine.
