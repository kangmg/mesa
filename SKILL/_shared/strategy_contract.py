"""One scientific and output contract for strategy generation and revision."""
import ast
import json
from pathlib import Path


def load_plan(path):
    text = Path(path).read_text(encoding="utf-8")
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        tree = ast.parse(text)
        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.Assign):
            raise ValueError("Strategy input must be JSON or one literal assignment")
        value = ast.literal_eval(tree.body[0].value)
    if not isinstance(value, dict):
        raise ValueError("Strategy plan must be an object")
    return value


def validate_plan(plan, target):
    if plan.get("target_task") != target:
        raise ValueError("Strategy revision changed the authoritative target")
    revised = "updated_strategies" in plan
    strategies = plan.get("updated_strategies" if revised else "strategies")
    if not isinstance(strategies, list):
        raise ValueError("Strategies must be a list")
    ids = [s.get("strategy_id") for s in strategies]
    if any(not isinstance(s, str) or not s for s in ids) or len(set(ids)) != len(ids):
        raise ValueError("Strategy IDs must be unique nonempty strings")
    order = plan.get("updated_prioritization" if revised else "prioritization", {}).get("recommended_order")
    if (not isinstance(order, list) or any(not isinstance(s, str) or s not in ids for s in order)
            or len(set(order)) != len(order)):
        raise ValueError("Recommended order must contain unique, declared strategy IDs")
    for strategy in strategies:
        support = strategy.get("author_claim_support_if_successful", {})
        computational = strategy.get("experiment", {}).get("computational", {})
        if not strategy.get("decision_target") or not computational.get("procedures"):
            raise ValueError("Every strategy requires a decision target and executable procedures")
        if (support.get("expected_strength") not in {"strong", "moderate", "weak"}
                or not support.get("maximum_supported_conclusion")
                or not isinstance(support.get("out_of_scope"), list)
                or any(not isinstance(s, str) or not s.strip() for s in support["out_of_scope"])):
            raise ValueError("Missing bounded claim support")
    def references(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key == "references":
                    required = {"extraction_artifact", "extraction_type", "inherited_source", "supporting_statement", "decision_role"}
                    if not isinstance(child, list) or not child or any(not isinstance(r, dict) or not required <= r.keys() for r in child):
                        raise ValueError("References must contain complete inherited source records")
                    roles = {"benchmark_constraint", "axiom", "mechanism", "method", "descriptor", "computational_test", "risk", "prioritization"}
                    if any(r["decision_role"] not in roles for r in child):
                        raise ValueError("Unknown reference decision_role")
                references(child)
        elif isinstance(value, list):
            for child in value:
                references(child)
    references(plan)


def validate_revision(plan, target):
    validate_plan(plan, target)
    context = plan.get("revision_context", {})
    changes = context.get("scope_changes")
    if not isinstance(changes, list):
        raise ValueError("Revision requires scope_changes (empty when unchanged)")
    for change in changes:
        if not isinstance(change, dict) or any(
                not isinstance(change.get(key), str) or not change[key].strip()
                for key in ("from_target", "to_target", "reason")):
            raise ValueError("Scope changes require from_target, to_target and reason")
    if plan.get("updated_prioritization", {}).get("recommended_order"):
        decision = plan.get("strategy_update_decision", {})
        for key in ("expected_evidence_gain", "stop_condition"):
            if not isinstance(decision.get(key), str) or not decision[key].strip():
                raise ValueError(f"Continuation requires {key}")

SCIENCE = """Plan catalyst research using UMA/MLIP relaxation, vibrations,
adsorption energies and supported thermochemical bookkeeping only. No VASP,
electronic-structure observables, NEB/barriers, kinetics, MD, wet-lab work,
coadsorption or water-covered slabs. Unsupported claim components stay explicitly
out of scope; thermodynamic trends are not kinetic or causal proof.

Preserve the authoritative target statement and complete author_reported_claim
object exactly. Separate directly testable, partially testable and unsupported
components. Every strategy must independently address one testable decision
target, isolate all relevant claim-defining variables with matched controls,
and state its maximum supported conclusion. Preparation alone is not a strategy.
If nothing is testable, return no strategies and explain the unsupported gaps.

Vary evidence-supported physical models (facet, composition, defects, ordering,
coverage where supported), not merely calculator settings. Order strategies to
relax important structural assumptions. Include formation/stability comparisons
for non-reference structures. Define an executable starting point, model family,
chemical states, ordered calculations, observables and acceptance criteria.
Label proposed mechanisms and expected results as hypotheses, not findings.

For reaction energetics, preserve balanced stoichiometry, initial/intermediate/
terminal states, gas/liquid/solvated/proton/electron references, units, ZPE,
entropy, solvation, potential and pH conventions. Use CHE, not unsupported
constant-potential calculations. Screening may use declared claim-critical states,
but representative models require the complete justified pathway. Never invent
a mechanism or omit unfavorable states to strengthen a conclusion.

Experimental extractions supply reported claims, material identity and benchmarks;
decompositions supply detailed modeling evidence; reviews supply broad context.
Keep these source roles separate. Inherit real references and attach them to
individual decisions. Never invent source claims, settings or numerical evidence.
"""

SCHEMA = """Use a literal Python dictionary assignment, no prose or code fences.
Use None for unknown scalars and [] for genuinely absent entries. Each references
field is a nonempty list of objects with extraction_artifact, extraction_type,
inherited_source (authors/year/journal/title/claim_used, or None),
supporting_statement and decision_role. Roles: benchmark_constraint, axiom,
mechanism, method, descriptor, computational_test, risk, prioritization.

Each strategy has these fields:
- strategy_id, title, decision_target;
- problem: question, unexplained_phenomenon, context, references;
- axioms.items: [{statement, source, references}];
- hypothesis: statement, derived_from_axioms, proposed_mechanism_or_prediction, references;
- experiment.computational: models, methods, procedures, references, mlip_settings;
  procedures are ordered executable strings; mlip_settings records only supported settings;
- results: expected_computational_results, computational_benchmark_comparisons,
  computational_tests_to_run (mechanism_and_descriptor_tests,
  selectivity_and_competing_pathway_tests, stability_and_surface_state_tests);
  each result/test item has statement, proposed/not-established status, references;
- author_claim_support_if_successful: expected_strength (strong/moderate/weak),
  maximum_supported_conclusion, out_of_scope (list of strings);
- conclusion: causal_mechanism (hypothesis only), design_principle,
  scope_or_limitations, references;
- decision_trace: [{decision, why_it_matters_for_target_task, references}].
"""

GENERATE = SCIENCE + SCHEMA + """
Output generated_strategies with target_task (statement, author_reported_claim,
material_domain, benchmark_constraints), input_artifacts (experimental_extractions,
paper_decompositions, general_insights, other_paper_extractions), strategies,
prioritization (recommended_order of IDs, referenced rationale, comparison_axes),
unsupported_gaps ({gap, why_it_matters, needed_computational_evidence} list).
Copy the authoritative target and claim from Generation context, not paraphrases.
"""

REVISE = SCIENCE + SCHEMA + """
Revise the queue from the original plan and terminal result evidence. A manuscript
is optional. Copy the entire original target_task object exactly, including
its constraints and author_reported_claim. Preserve inherited sources. Distinguish
established findings, interpretation, failures and missing evidence. Do not
assume that the completed attempt succeeded. Weak evidence does not automatically
justify repair or another strategy. Default success target is bounded thermodynamic
support from complete justified energy diagrams, not kinetics or full experimental proof.
Read thermodynamic_assessment separately from workflow classification; legacy
manuscript_ready is not proof of the whole claim. Preserve negative findings.
Record revision_context.scope_changes as a list of {from_target, to_target, reason},
empty when unchanged. Activity, stability and reconstruction are distinct targets:
a favorable activity diagram cannot relabel negative stability evidence as success.
Keep the original target_task unchanged even when an authorized subtarget changes.
For any nonempty queue, strategy_update_decision must include expected_evidence_gain
and stop_condition: identify the missing observable, acceptance threshold and bounded
test likely to change the thermodynamic verdict. Respect user stop boundaries.
Operational repair fixes a specific defect under unchanged scientific criteria;
generic warnings are not defects. New physical models or convergence regions are
extensions. Do not reset exhausted repair chains or repeat failed extensions under
new IDs. After a bounded extension fails, use its results and literature to revise
the physical hypothesis/model instead of repeating the same failed test.
Continue toward positive thermodynamic support within the authorized research
scope. Negative or unresolved strategies normally require an evidence-backed
repair, extension or replacement rather than an empty queue. Preserve their
verdicts; never weaken acceptance criteria or substitute a different claim for success.
Use stop_or_finalize when support is obtained or a user stop boundary is reached.
If no defensible supported test can be formed, state the concrete limitation;
do not invent evidence or loop indefinitely. A requested
strategy count is an upper bound, not a requirement to invent work.
Supporting artifacts may include result-led follow-up literature extractions.
Use them to interpret the observed result and choose the next test; distinguish
literature claims from computed evidence and retain contrary findings. They do
not change completed numerical results or the recorded outcome classification.
No new literature is a valid input state, not a reason to stall or invent sources.
Output updated_strategy_plan with target_task, revision_context (completed_strategy_id,
original_strategies_artifact, result_artifact, supporting_artifacts, result_summary),
completed_strategy_assessment (assessment, what_was_established, what_remains_unresolved,
implications_for_original_plan), strategy_update_decision (decision, next_strategy_id,
referenced rationale, changes_to_original_plan), updated_strategies,
updated_prioritization (recommended_order, referenced rationale, comparison_axes),
retired_or_deprioritized_strategies and new_unsupported_gaps.
Decisions: maintain_sequence, revise_next_strategy, reprioritize_existing_strategy,
add_new_direction, repair_completed_strategy, stop_or_finalize.
Updated strategies use the shared strategy schema plus origin, supersedes and
revision_reason. Carry forward every still-eligible strategy, not only changed
ones. References may cite result/supporting artifacts with extraction_type=result.
"""
