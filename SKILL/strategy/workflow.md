# Strategy workflow

Use generate-strategies to generate, select and revise the evidence-backed
queue. Strategy work does not execute calculations or write manuscripts.
Keep the authoritative claim, inherited references, bounded decision targets
and explicit computational procedures. Generation retains its original prompt
and schema; strategy_contract.py supplies shared validation and the revision
prompt. Propose only supported MLIP work.

Select one strategy from updated_prioritization.recommended_order when present,
otherwise prioritization.recommended_order. Skip completed, retired, blocked
and superseded entries, using embedded status or explicitly supplied legacy
status records. Do not choose from memory or invent missing strategy definitions.
Record any user-authorized queue override and its reason in the plan.
The selected artifact carries its source, strategy, scope and skipped entries.

Selected procedures become the recipe contract. Use
generate-explicit-calculation-recipe before modeling or execution. Scientific
changes need a revised strategy/recipe, not edits to finalized execution records.

After terminal P diagnoses and evidence exist, classify-strategy-outcome
assembles the bounded evidence and chooses the next route. Operationally
repairable defects differ from scientific extensions/replacements; negative
findings are not external blockers. Classification itself performs no repair.

Before revision, use delegate-literature-workflow for one bounded result-led
search/download/extraction refresh as defined in the literature workflow.
Pass returned extraction paths directly through repeated `--supporting-artifact`
alongside `--result OUTCOME.json`; no manuscript or refresh report is required.
No new useful literature is valid; proceed with existing evidence rather than
retrying indefinitely or delaying operational repairs. Preserve the completed
outcome; literature may change the next plan, not the past numerical verdict.

Revise the queue using classification, recipe coverage, accepted/caveated results,
missing evidence and available follow-up literature. Preserve the original claim;
distinguish established results from interpretations and proposed work.
Keep all still-eligible strategies in the updated plan. Maintain, revise,
reprioritize, repair, retire, add a supported direction, or stop with evidence.
The revised recommended_order governs the next cycle.

## Decision and stopping contract

Judge bounded thermodynamic support, negative evidence or unresolved evidence
separately from the next action; full kinetic/experimental proof is not required.
Preserve the original claim and record changed subtargets in revision_context.scope_changes
(from_target, to_target, reason), empty when unchanged. Activity is not stability.
Continue only for a concrete authorized test likely to change the thermodynamic
verdict; record expected_evidence_gain and stop_condition in strategy_update_decision.
Repair fixes a demonstrated defect without changing the scientific contract;
warnings alone do not justify it. New models/active regions are extensions.
Respect R1/R2 limits across renamed recipes. After a failed bounded extension,
revise the hypothesis/model using results and literature rather than repeating it.
Continue toward positive thermodynamic support within the authorized research
scope; negative or unresolved strategies normally lead to repair, extension or
replacement, not an empty queue. Finalize after support is obtained or a user stop
boundary is reached. If no defensible supported test can be formed, report the
concrete limitation rather than inventing evidence, weakening criteria or looping.
