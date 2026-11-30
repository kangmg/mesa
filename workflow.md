# MESA lightweight workflow

This checkout executes catalyst research with UMA/MLIP only. Root rules take
precedence over older domain/skill instructions. Historical project artifacts
remain readable and are not rewritten or deleted by migration.

## Working contract

- Save research outputs in `project/<project_name>/`, in English.
- Use the existing project and user instructions. Ask only for information
  whose absence prevents a correct next step.
- A request to run research authorizes continuation through its requested
  endpoint. Setup, downloads, handoffs, and routine repairs need no repeated
  confirmation. Setup-only requests still stop after setup.
- Read the relevant domain workflow and narrow skill when needed; avoid
  reloading unchanged instructions.
- No mandatory goal, full-access gate, environment-wide doctor, manual download
  pause, startup report, or per-skill call log.
- Check only the runtime needed now. Missing optional tools do not block
  independent work.
- Keep factual provenance, numerical validation, convergence checks, dependency
  checks, and claim/evidence boundaries. Never present an uncomputed quantity
  or an MLIP proxy as DFT electronic-structure evidence.

## Backend

UMA/MLIP is the sole execution backend. Profiles may specify MLIP resources and
scientific constraints; they cannot enable VASP execution in this checkout.
POSCAR is a supported structure format, not authorization to run VASP.
Existing VASP outputs can be read as explicitly identified external evidence;
do not submit VASP jobs or start refinement overlays. VASP-specific skill
modules are retired from the active tree. Historical numerical evidence
remains readable without reinstalling these entry points.

Plan only operations supported by the installed MLIP calculators. Keep
unsupported electronic-structure, charge, or kinetic evidence visibly missing
or out of scope, without manufacturing substitute proof.

## Research loop

1. Reuse literature evidence; otherwise search, automatically download, and
   extract accessible papers via the literature workflow.
2. Generate or update strategies and select one current strategy.
3. Translate its procedures into P/C recipes, then plan E dependencies.
4. Execute ready E units, validate outputs, and finish E/C/P provenance.
5. Evaluate scientific results and decide whether to finish, repair, extend,
   or replace the strategy.
6. Run one bounded result-led literature refresh via delegate-literature-workflow:
   search, automatically download and extract a few relevant new papers, reusing
   existing evidence. No new useful papers is a valid outcome, not a gate.
7. Update the strategy queue from the results and refreshed literature. A manuscript or
   duplicate result report is not a prerequisite for the next strategy.
8. Produce a manuscript only when requested; reuse the same accepted evidence.

The default scientific endpoint is bounded thermodynamic support from energy
diagrams, not full experimental or kinetic proof. Keep supported/negative/unresolved
assessment separate from continuation. Preserve the original claim when changing
subtargets; activity support does not substitute for stability support. Follow the
strategy workflow's evidence-gain and stopping rules. Continue toward positive
thermodynamic support through evidence-backed strategy revision; a negative
strategy alone is not a reason to end the research loop. Respect user stop limits
and genuine blockers, and never weaken criteria or hide negative evidence.

Reuse existing successful stages. Checkpoints are their actual artifacts,
not extra progress reports. `initialize-mesa` is an optional convenience entry.

## Domain references

Read only the domains needed by the current operation:
- `SKILL/literature/workflow.md`
- `SKILL/strategy/workflow.md`
- `SKILL/orchestration/workflow.md`
- `SKILL/modeling/workflow.md`
- `SKILL/calculation/workflow.md`
- `SKILL/analysis/workflow.md`
- `SKILL/figure/workflow.md`
- `SKILL/manuscript/workflow.md`

## E/C/P contract

P is an original procedure, C is a calculation recipe, E is an executable
operation. Preserve their scientific meaning and provenance.

```text
strategy_execution/<strategy_id>_explicit_recipe/
  recipe_index.json
  execution_plan.json
  P###/
    procedure.json
    mapping.json
    procedure_diagnosis.json
    C###/
      recipe.json
      execution_manifest.json
      E###/
        execution_manifest.json
        execution_diagnosis.json
        repair_decision.json
  E###/  # shared by multiple C consumers
    execution_manifest.json
    execution_diagnosis.json
    repair_decision.json
```

Retain the existing manifest schemas and separate factual execution from
scientific acceptance. A shared E executes once and every consuming C points
to the exact artifacts it used. Keep E/P repair records only when that stage
requires them; preserve finalized attempts and use at most R1/R2 for operational
repairs. Recipe or scientific changes belong to strategy revision.
New runs use P###/C###/E### without calculations/execution/units wrappers.
Read historical paths from their index/plan; never move existing run artifacts.

Use delegate-strategy-execution's deterministic recorder and aggregator.
Missing-evidence records are needed only for genuinely
absent required outputs. Do not generate empty missing-evidence reports.

## Concurrency

Maximize useful concurrency: fill available worker slots with independent ready
work and refill them as results arrive, rather than waiting for a whole batch.
Spawn fresh task-local workers at stage/strategy boundaries; do not carry the
initial literature team through the research loop. Retire completed assignments
after processes exit. Reuse a worker only within its bounded assignment/repairs.
Do not create extra agents for trivial bookkeeping or duplicate an active task.
The parent owns strategy decisions, shared-file merging and C/P aggregation.
Partition literature by search section or unique paper/role, and execution by
E unit, with disjoint outputs and no nested delegation.
Dependencies must have validated usable artifacts; a
terminal failure alone does not release a dependent task. Shared E ownership
is unique. Never dispatch the same E or overlapping repair chains twice.
Limit work to agent slots, API rate limits and CPU/GPU memory capacity; do not
equate agent concurrency with GPU capacity. Back off on resource saturation.
When only one worker is available, use the same plan
sequentially without a delegation-availability gate.

## Minimal artifacts

Keep machine-readable stage outputs required by a downstream consumer,
E/C/P provenance, source PDFs, structures, raw numerical results, and requested
deliverables. Do not create a Markdown copy, summary, ledger, prompt dump,
handoff report, checkpoint file, or QA report solely because an older skill
lists it. Use compact conversation updates for progress.

Where a script still emits legacy extras, preserve compatibility until its
consumer is migrated; do not delete files from previous runs automatically.
Debug output and skill-call logs are opt-in. One shared SQLite LLM cache may
store validated reusable responses and usage, instead of per-call files.

Do not create report-only C/E tasks for caveats, settings or provenance; embed
them in the owning calculation's existing result. Share identical analyses.
One authoritative numerical table may serve several comparisons via references;
do not save filtered copies solely to hand data to the next step.
Keep geometry/site review fields in analysis_summary.json or the batch result,
not per-candidate geometry_review.json files. Pipe outcome assembly to its
classifier instead of saving *_outcome_input.json. Source PDFs are shared across
literature sections, not copied. Reuse recorded gas/clean-slab references by path.

Do not collapse distinct scientific quantities, remove raw evidence, or change
accepted numerical results as a file-count optimization.

Adsorption defaults to at most four candidates per slab/adsorbate, selected from
existing papers or targeted web search before placement, not exhaustive site
enumeration. No rationale, selection report or expansion report is required.
Keep executable choices and required structure/numerical provenance only.
Do not silently truncate finalized recipes; apply this default when preparing
new strategies/recipes and revise incompatible old plans before execution.
