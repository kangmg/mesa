---
name: classify-strategy-outcome
description: Assemble terminal E/C/P evidence and classify a strategy's next route without performing repairs or rewriting its queue.
---

Read `SKILL/strategy/workflow.md`. Pipe the assembled evidence without saving it:
```bash
set -o pipefail
python scripts/prepare_strategy_outcome_input.py --project-root ROOT --strategy-artifact PLAN \
  --strategy-id S1 --recipe-root RECIPE |
python scripts/classify_strategy_outcome.py --input - --output OUTCOME.json
```
Script paths are relative to this skill directory; run from the repo with full paths.
Add `--missing-evidence` only for actual records.
Use repeated `--scientific-output PATH` to embed only the final scientific
tables/decisions needed for judgment, rather than every raw calculation JSON.
Paths must already be listed by terminal P diagnoses. All listed files are checked
for existence, and coverage, gaps and missing-evidence records remain intact.
Include results that challenge the claim; selection must not hide failed endpoints.

The assembler validates every recipe procedure and its authorized R1/R2 chain,
then reads selected JSON outputs_for_strategy_diagnosis within project-root.
Without explicit selection it reads all listed outputs as JSON. No raw logs,
extra searches or nested-reference expansion.
Missing procedures/references, duplicate IDs and incomplete repairs fail.
Legacy provenance_supersession.json is accepted only for explicitly authorized
removal of redundant non-JSON paths, never changes to scientific content.

The assembler's `--output` is a debug export; existing input files remain readable.
Classifier `--dry-run` validates without an API call. Classify after terminal execution:
1. repair_current_strategy: bounded correction restores intended evidence without
   changing hypothesis/direction/procedures.
2. blocked: external conditions or insufficient records prevent judgment and
   there is no actionable in-scope repair.
3. finalize: positive bounded thermodynamic support obtained, a user stop boundary
   reached, or a concrete limitation leaves no defensible continuation. A negative
   strategy alone does not end the research loop; revise toward positive support.
4. extend_strategy: one bounded new procedure closes a localized evidence gap.
5. prerequisite: actual outputs enable another planned strategy, supported by queue rationale.
6. replace_strategy: negative/unpromising evidence or a changed central hypothesis.

Negative scientific results are not blocked. Output records strategy_id,
classification, concise reason, exact evidence_sources and class-specific
next_run (one to six concise report items, no fixed prefixes); blocked alone has a blocker.
Repair/extend target the current strategy. finalize/blocked have no
next_run. Reject invented sources, unknown IDs or contradictory fields.
This skill classifies only; queue revision belongs to generate-strategies.

New outcomes use schema 1.1 with thermodynamic_assessment: verdict
(supported/negative/unresolved), target, claim_relation (aligned/partial/different),
strength (strong/moderate/weak/none), and limitations. Judge the declared energy
diagram, not uncomputed kinetics. Diagnostic completion is not scientific support.
Activity support cannot replace stability support. Legacy 1.0 manuscript_ready
records remain readable but are not emitted. Apply the strategy workflow's
continuation rules; no extra assessment report or model call is required.
