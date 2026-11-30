# MESA lightweight

This repository automates catalyst research with UMA/MLIP only.
API credentials are in `DEPENDENCY/.env`; never print their values.

Read `workflow.md` before scientific work and the relevant
`SKILL/<domain>/workflow.md` before domain execution. Load these explicitly,
not through project_doc_fallback_filenames.

## Skills

Inspect the skill index and read the narrowest applicable SKILL.md.
Use its tools and contracts. For skill edits, use skill-creator. If no skill
applies, state "No matching skill found; proceeding without a skill."

Resolve old skill names through `SKILL/aliases.json` and load the owning
current SKILL.md. Former skill directories may remain as implementation modules;
they are not independent agent entry points. Retired VASP-only names do not run.

User instructions and the lightweight root workflow override older skill
requirements for manual downloads, repeated confirmations, duplicate reports,
and per-skill logs. Preserve scientific validation and E/C/P provenance.

## Projects

Save research outputs under `project/<project_name>/` unless the user gives a
concrete alternative. All saved research artifacts are English; conversation
may use the user's language. Read the selected project profile for objective,
sources, MLIP resources, and constraints. Do not modify historical results
during repository refactoring.

MLIP is the only execution backend. Do not ask for a backend choice or submit
VASP jobs. POSCAR inputs and explicitly identified historical evidence remain
usable. Never substitute MLIP geometry for missing electronic-structure proof.

Use initialize-mesa only for needed environment setup and initialize-project
for missing project identity/profile information. Continue an already
authorized research run without a separate startup approval. Setup-only
requests do not initiate research.

## Delegation

Use subagents only for tasks whose applicable workflow calls for them.
Maximize useful concurrency for independent ready work within agent, API,
CPU and GPU capacity; do not default to one-worker-at-a-time dispatch.
Literature preparation uses bounded workers for independent search sections
and paper batches, with automatic download and extraction and no manual phase.
Strategy execution uses independent E workers as described by
delegate-strategy-execution. The parent owns dispatch, shared-file merging,
unique shared-E ownership, and C/P aggregation. No nested workers or overlapping writers.
Pass task-local paths instead of full conversation history.
Workers are task-scoped, not a persistent team: use fresh workers at each stage
and strategy boundary. Do not carry literature workers into modeling/execution.
Retire finished workers after their processes stop; never reuse them for unrelated work.
If delegation is unavailable, continue sequentially in the parent.

## Artifacts and logging

Follow the root workflow's minimal artifact contract. Keep required
machine-readable handoffs and numerical evidence; omit duplicate Markdown,
prompt dumps, startup reports, empty ledgers, and routine skill-call logs.
Logging is opt-in. Never read, rewrite, or delete an existing skill_call_log.md
unless the user asks for a log audit or cleanup.
