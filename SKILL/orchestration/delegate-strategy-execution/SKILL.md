---
name: delegate-strategy-execution
description: Execute an MLIP dependency graph with independent E workers and deterministic C/P aggregation.
---

# Execute an MLIP dependency graph with independent E workers and deterministic C/P aggregation

Read the root workflow and `SKILL/orchestration/workflow.md` when present.
The parent owns dispatch and C/P aggregation. Maximize useful concurrent E
workers within available agent slots and CPU/GPU capacity, rather than defaulting
to sequential dispatch. Workers receive only assigned E IDs, plan/recipe/profile
paths and resource limits; no inherited conversation, nested delegation or writes
to other units. Scientific diagnostics are explicit, never inferred from exit
status. Preserve finalized attempts and at most R1/R2 operational repairs.
Spawn fresh workers for each bounded E assignment or coherent E batch and each
new strategy. Never reuse literature workers or completed workers for unrelated
stages. The same worker may finish its assigned task's operational repair chain.

1. Inspect `execution.py ready`; dispatch ready units with validated usable
   dependencies and disjoint output paths. Keep an in-memory active-E/resource
   assignment in the parent: `ready` is not a reservation and can include active
   units. Exclude those units and their entire repair chains before dispatch.
2. Give every shared E exactly one owner across all consuming C/P branches.
   Reserve CPU/GPU capacity before launching; agent slots are not GPU capacity.
   Parallel CPU work may continue while GPU work is serialized.
3. As each worker returns terminal paths, validate its E provenance and outputs,
   confirm its compute processes have exited, release its assignment, and refill
   available slots with newly ready work. Include process/job identifiers in
   compact worker returns when computation outlives a tool call.
   Parent alone aggregates C/P; never accept partial worker files as terminal.
   Continue independent branches after failure. Do not redispatch uncertain
   active work until the original worker/process is confirmed stopped.

After parent restart/context loss, reconcile existing E attempts with live worker
and process/job status before dispatch. Use tool-session exit or scheduler/process
status as evidence; a missing agent message or result file is not proof of exit.
Unknown ownership keeps that E and its reserved resources blocked, not unrelated work.

Use sequential execution when dependencies/resources require it or delegation
is unavailable. Keep dispatch bookkeeping in the conversation, not another
ledger or handoff file. Manifest writing and aggregation need no extra agents.
Keep custom geometry/site assessments inside the existing batch result or
analysis summary, not a geometry_review.json for each candidate. Do not create
wrapper scripts merely to copy/rename JSON, cache paths, or save brief caveats.
Reference shared numerical tables and prior gas/slab results instead of copying.

## Execution tools

- `SKILL/orchestration/delegate-strategy-execution/scripts/execution.py`
- `SKILL/orchestration/record-missing-evidence/scripts/record_missing_evidence.py`

`execution.py ready --recipe-root ROOT` reports dispatchable E IDs without
creating files. `record --recipe-root ROOT --execution-id E001 --input -`
accepts JSON on stdin, avoiding a separate handoff file. Supply
`input_artifacts`, `output_artifacts`, `execution_status`, `verdict`, `decision`,
`reason`, `diagnostic_method`, `skill_or_script_used`, and `command`.
Paths in the payload are absolute; outputs belong to the assigned E attempt.
Use `--attempt 1` or `2` only after the previous `repair_once` decision.
`--allow-warn` explicitly permits caveated upstream results; it is off by default.
`aggregate --recipe-root ROOT` derives C/P coverage without an LLM call.
Completed warn/no_repair E records remain caveated findings, not execution gaps.
Failed, missing-output, unknown or explicitly escalated E evidence still escalates;
warnings never become a scientific pass. Dependency --allow-warn remains explicit.
Ready-work inspection and completed-result recording use one dependency check.
Ready/aggregate resolve each E chain once per operation, never a persistent
state cache. Incomplete E records cannot finalize P from stale C manifests.

This skill owns the former operations: `manage-execution-unit`, `manage-calculation`, `manage-procedure`, `record-missing-evidence`. Resolve old names through `SKILL/aliases.json`.
