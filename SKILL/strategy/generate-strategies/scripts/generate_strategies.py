#!/usr/bin/env python3
"""Generate referenced computational chemistry strategies from extraction artifacts."""

from __future__ import annotations

import sys as _mesa_sys
from pathlib import Path as _MesaPath
_mesa_sys.path.insert(0, str(next(p for p in _MesaPath(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from mesa_io import (output_text_1 as output_text)

import argparse
import ast
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


API_URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = "gpt-5.6-sol"
MAX_ARTIFACT_BYTES = 2 * 1024 * 1024
CLAIM_HEADING = "author_reported_claim"
NOT_STATED = "not explicitly stated"

STRATEGY_PROMPT = """You are generating computational chemistry strategies for a target materials or chemistry task.


1. Task and Objective

* Generate multiple distinct, self-contained computational strategies that can support the authoritative target claim by synthesizing the provided artifacts.
* Each strategy must produce an interpretable conclusion about a directly or partially testable component of the authoritative claim.
* Define a strategy primarily by the physical model, structural hypothesis, matched comparisons, and scientific uncertainty it resolves.
* For surface-catalyst tasks, prioritize evidence-driven evolution of slab models and local active-site models.
* Do not define separate strategies solely by changing the calculator, functional, correction method, or analysis technique.
* Treat calculation-method changes as validation or refinement within a strategy unless method sensitivity is explicitly the scientific question.
* Arrange the recommended strategy order so that later strategies relax important structural assumptions of earlier models and test whether the central conclusion remains valid.
* Generate strategies at the strongest mechanistic depth supported by the authoritative claim, extraction artifacts, and available computational capabilities.
* Do NOT increase mechanistic ambition by rewriting, extending, or strengthening the target claim.


2. Input Artifacts and Source Roles

* Use the provided experimental extraction, paper decomposition, general paper insight, Generation context, and optional reaction-pathway prior only for their designated roles.
* Use experimental extraction for author-reported claims, observed material identity, measured facts, performance benchmarks, and constraints that the calculations should explain.
* Prefer paper decomposition for detailed mechanisms, structural models, computational methods, and calculation settings.
* Prefer general paper insight for broad design principles, descriptors, field bottlenecks, alternative explanations, and computational opportunities.
* Use Generation context to determine the authoritative target, and treat any reaction-pathway prior only as a candidate hypothesis library rather than an established mechanism.


3. Target Claim and Autority Rules

* When author_reported_claim is present, copy its statement exactly into target_task.statement and copy the complete object into target_task.author_reported_claim. Otherwise, copy Generation context target_task exactly and set author_reported_claim to None.
* Preserve the authoritative claim exactly, but decompose it internally into scientifically meaningful claim components for computational scope assessment.
* Classify each component as directly testable, partially testable, or not testable using the supported computational capabilities.
* Generate strategies only for directly or partially testable components. For partial tests, state exactly what is evaluated and do not present a descriptor, thermodynamic tendency, or necessary condition as proof of the complete claim.
* Explicitly skip components that require experiments or unsupported calculations. Do not invent a proxy strategy for them, and if no component is computationally testable, generate no strategy.
* Identify the claim-defining variables: the material, structural, compositional, or mechanistic variables whose presence, variation, or relationship is necessary to evaluate the selected claim component.
* Every standalone strategy must explicitly model and isolate all computationally addressable claim-defining variables relevant to its decision_target using appropriate matched comparisons.
* A calculation that omits a relevant claim-defining variable may be included only as a prerequisite or control within a complete strategy; do not emit or prioritize it as an independent claim-supporting strategy.
* Claim components outside the supported computational capabilities may remain explicitly out of scope and do
not invalidate an otherwise claim-relevant strategy.


4. Structural-model selection and evolution rules:

* Strategy diversity must primarily arise from different physical-model hypotheses, not different calculation methods.
* For a surface-catalyst task, consider only evidence-supported structural axes such as facet, termination, surface composition, atomic ordering, segregation, reconstruction, defect state, strain, local atomic ensemble, adsorption geometry, or coverage.
* Use matched controls so that the intended structural variable is isolated. When comparing compositions, preserve the relevant facet and conditions; when comparing facets, provide corresponding reference models when required to separate facet and composition effects.
* Expand several structural axes simultaneously only when they cannot be scientifically separated, and state the resulting limitation.


5. Supported Computational Capabilities

* Supported model-building operations include bulk, slab, gas-phase, and adsorption site selection, together with only the structural modifications explicitly available in the provided capability registry.
* The only atomic simulation engine in this checkout is MLIP (UMA), including when historical inputs mention VASP.
* MLIP supports geometry relaxation and vibrational calculations.
* Do not plan VASP execution, DOS, Bader charge, wavefunction, or charge-density calculations. Keep claims requiring unsupported evidence explicitly out of scope; do not replace them with geometry proxies.


6. Prohibitied Strategies and Claims

Prohibited computational work:
  Co-adsorption modeling
  Water covered slab structure strategies,
  transition-state searches, 
  NEB calculations, 
  activation-barrier calculations, 
  reaction-rate calculations, 
  microkinetic modeling, 
  molecular dynamics, 
  or any other unsupported computational method.
Prohibited workflows:
  synthesis, 
  catalyst preparation, 
  microscopy, 
  spectroscopy, 
  electrochemical cell testing, 
  isotope labeling, 
  product quantification, 
  Faradaic-efficiency measurement, 
  H-cell experiments, 
  zero-gap experiments, 
  or any other wet-lab workflow.
* Do not generate experimental strategies.
* Do not rename, approximate, or replace an unsupported calculation with an assumed or qualitative substitute.
* Do not calculate or invent an activation barrier from adsorption energies or reaction free energies.

Unsupported requirements:

* If the authoritative claim cannot be fully tested without a prohibited or unsupported calculation, state that limitation explicitly.
* In that case, provide only the strongest supported computational test and clearly delimit the conclusion it can support.


7. Definition of a Complete Strategy

Each strategy must be a self-contained claim-supporting workflow by itself.

A complete strategy must contain:

  0. Mechanistic explanation supports the author-reported claim.
  1. The exact authoritative claim or claim component being tested.
  2. A clearly labeled computational hypothesis.
  3. The explicitly and unambiguously described entry point that anyone can execute the strategy from scratch.
  4. The material, surface, active-site, and adsorbate models to construct.
  5. Matched control models that isolate the variable tested by the hypothesis.
  6. The chemical states, adsorbates, or reaction pathways to evaluate.
  7. An ordered sequence of supported calculations.
  8. The computational observables and comparisons to be obtained.
  9. And requested fields on following python dictionary structure.
  10. A complete free-energy diagram, which has entire intermediate states.


Completeness rules:

* Model construction, adsorption-site enumeration, geometry relaxation, intermediate enumeration, or adsorption-energy calculation are calculation stages not a complete strategy.
* If two proposed strategies must be combined to reach one primary claim-level conclusion, merge them into one strategy.
* Every strategy must independently produce an interpretable result concerning the authoritative claim.

Strategy specific rules:
  1. When a strategy introduces doping, substitution, vacancies, reconstruction, segregation, or another non reference structure, include the stability or formation comparison needed to establish that the proposed model is physically plausible.
  2. Include precovered, coadsorbed, or coverage-dependent models only when the experimental evidence, literature, or preceding computational result identifies adsorbate interactions or surface coverage as a claim-relevant uncertainty.
  3. CHE (Computational Hydrogen Electrode) method is always recommended for electrochemical energy calculation. Method called grand canonical electrode potential or constant charge potential methods are the more specific method to implement actual potential in the DFT. These are currently not implemented here, thus use the computational hydrogen electrode method for now.
  4. For long reaction sequences, use claim-critical intermediate states for efficient screening of the model family, then calculate the complete pathway for the representative models selected by the declared screening rule.
  5. Alloy (binary, ternary, or more) slab can have diverse atomic combinations. Consider screening candidate structures in slab generation.


8. Reaction and Mechanistic Modeling Rules

* Keep observations distinct from causal mechanisms, and label any mechanism not directly supported by the extraction artifacts as a hypothesis.
* If no artifact or pathway prior supports a detailed mechanism, do not invent one. State the limitation and use only the strongest supported intermediate or thermodynamic comparison.
* For every free-energy strategy, define the balanced overall reaction and explicitly include the initial state, every evaluated intermediate, and the terminal state. Map each state to an explicit computational model or thermodynamic reference, including gas, liquid, solvated, proton, and electron references when applicable.
* State the free-energy reference convention and applicable corrections for zero-point energy, entropy, solvation, potential, and pH. Do not omit unfavorable states or interpret an uphill free-energy step as an activation barrier or kinetic rate-determining step.
* One strategy should include entire reaction coordinate. Do not compress intermediate states.


9. General requirements:
* Output exactly one Python assignment named generated_strategies.
* Use valid Python syntax with double-quoted string keys and string values.
* Use None for unavailable scalar values.
* Use empty lists when no supported entries exist.
* Do not invent references, paper metadata, mechanisms, settings, experimental values, or source claims.
* Every decision must include explicit references showing where it came from.
* Every field named "references" must contain at least one complete reference object.
* References must be inherited from the extraction artifacts. If an extraction artifact contains source metadata from a cited paper, preserve that metadata under inherited_source.
* If source metadata is unavailable, set inherited_source to None and still identify the extraction artifact plus supporting statement.
* Results in this output are proposed expected computational results, computational checks, or benchmark comparisons, not established current-paper findings. Mark that status explicitly.
* Do not collapse all evidence into one generic bibliography. Attach references directly to the decision or claim they support.
* The "experiment" object in every strategy must contain computational experiments only.
* Schema notation: Replace every REFERENCE_DICT with a non-empty list of complete reference objects; never output the literal placeholder.

Reference schema (REFERENCE_DICT):
{
    "extraction_artifact": "...",
    "extraction_type": "experimental_extraction | paper_decomposition | general_insight | paper_extraction",
    "inherited_source": {
        "authors": "...",
        "year": ...,
        "journal": "...",
        "title": "...",
        "claim_used": "..."
    },
    "supporting_statement": "...",
    "decision_role": "benchmark_constraint | axiom | mechanism | method | descriptor | computational_test | risk | prioritization"
}

Use this exact top-level schema:
generated_strategies = {
    "target_task": {
        "statement": "...",
        "author_reported_claim": {
            "statement": "...",
            "source_locations": {
                "abstract": "...",
                "conclusion": "..."
            },
            "extraction_artifact": "..."
        },
        "material_domain": "...",
        "benchmark_constraints": [
            {
                "constraint": "...",
                "references": [REFERENCE_DICT]
            }
        ]
    },
    "input_artifacts": {
        "experimental_extractions": ["..."],
        "paper_decompositions": ["..."],
        "general_insights": ["..."],
        "other_paper_extractions": ["..."]
    },
    "strategies": [
        {
            "strategy_id": "S1",
            "title": "...",
            "decision_target": "...",
            "problem": {
                "question": "...",
                "unexplained_phenomenon": "...",
                "context": "...",
                "references": [REFERENCE_DICT]
            },
            "axioms": {
                "items": [
                    {
                        "statement": "...",
                        "source": {
                            "authors": "...",
                            "year": ...,
                            "journal": "...",
                            "title": "...",
                            "claim_used": "..."
                        },
                        "references": [REFERENCE_DICT]
                    }
                ]
            },
            "hypothesis": {
                "statement": "...",
                "derived_from_axioms": ["..."],
                "proposed_mechanism_or_prediction": "...",
                "references": [REFERENCE_DICT]
            },
            "experiment": {
                "computational": {
                    "models": ["..."],
                    "methods": ["..."],
                    "dft_details": {
                        "code": "...",
                        "functional": "...",
                        "pseudopotentials_or_paw": "...",
                        "plane_wave_cutoff": "...",
                        "k_point_mesh": "...",
                        "convergence_criteria": "...",
                        "dispersion_correction": "...",
                        "slab_model": "...",
                        "adsorption_sites": ["..."],
                        "transition_state_method": "...",
                        "thermodynamic_corrections": "...",
                        "other_settings": ["..."]
                    },
                    "procedures": ["..."],
                    "references": [REFERENCE_DICT]
                }
            },
            "results": {
                "expected_computational_results": [
                    {
                        "statement": "...",
                        "status": "proposed expectation, not established",
                        "references": [REFERENCE_DICT]
                    }
                ],
                "computational_benchmark_comparisons": [
                    {
                        "statement": "...",
                        "status": "benchmark comparison to compute, not established",
                        "references": [REFERENCE_DICT]
                    }
                ],
                "computational_tests_to_run": {
                    "mechanism_and_descriptor_tests": [
                        {
                            "statement": "...",
                            "status": "calculation to run",
                            "references": [REFERENCE_DICT]
                        }
                    ],
                    "selectivity_and_competing_pathway_tests": [
                        {
                            "statement": "...",
                            "status": "calculation to run",
                            "references": [REFERENCE_DICT]
                        }
                    ],
                    "stability_and_surface_state_tests": [
                        {
                            "statement": "...",
                            "status": "calculation to run",
                            "references": [REFERENCE_DICT]
                        }
                    ]
                }
            },
            "author_claim_support_if_successful": {
                "expected_strength": "strong | moderate | weak",
                "maximum_supported_conclusion": "...",
                "out_of_scope": ["..."]
            },
            "conclusion": {
                "causal_mechanism": "...",
                "design_principle": "...",
                "scope_or_limitations": "...",
                "references": [REFERENCE_LIST]
            },
            "decision_trace": [
                {
                    "decision": "...",
                    "why_it_matters_for_target_task": "...",
                    "references": [REFERENCE_LIST]
                }
            ]
        }
    ],
    "prioritization": {
        "recommended_order": ["S1"],
        "rationale": [
            {
                "statement": "...",
                "references": [REFERENCE_LIST]
            }
        ],
        "comparison_axes": [
          "claim relevance",
          "structural uncertainty resolved",
          "quality of matched controls",
          "model-space coverage",
          "feasibility",
          "evidence strength",
          "risk"
      ]
    },
    "unsupported_gaps": [
        {
            "gap": "...",
            "why_it_matters": "...",
            "needed_computational_evidence": "..."
        }
    ]
}

10. Definitions of Selected generated_strategies Fields:
"decision_target": The specific component or causal link within the author-reported claim that the strategy is designed to evaluate computationally.
"author_claim_support_if_successful": The strongest bounded mechanistic support that the strategy may provide for the author-reported claim if its expected computational outcome is obtained.
"unsupported_gaps": If a strategy cannot be supported by the extraction artifacts, do not include it as a strategy. Put the missing idea in unsupported_gaps instead.
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate referenced computational chemistry strategies from saved "
            "extraction outputs."
        )
    )
    parser.add_argument(
        "--target-task",
        default="",
        help=(
            "Fallback target task when no experimental extraction contains an "
            "author_reported_claim. When a claim exists, this value may only "
            "select that exact claim."
        ),
    )
    parser.add_argument(
        "--material-domain",
        default="",
        help="Optional material or chemistry domain.",
    )
    parser.add_argument(
        "--experimental-extraction",
        action="append",
        type=Path,
        default=[],
        help=(
            "Saved output from extract-data-from-experiment. May be repeated. "
            "Used only as benchmark constraints, not as experimental strategy input."
        ),
    )
    parser.add_argument(
        "--paper-decomposition",
        action="append",
        type=Path,
        default=[],
        help="Saved output from decompose-chemistry-paper-pdf. May be repeated.",
    )
    parser.add_argument(
        "--general-insight",
        action="append",
        type=Path,
        default=[],
        help="Saved output from extract-general-insight-pdf. May be repeated.",
    )
    parser.add_argument(
        "--paper-extraction",
        action="append",
        type=Path,
        default=[],
        help="Generic paper extraction artifact when subtype is unknown. May be repeated.",
    )
    parser.add_argument(
        "--num-strategies",
        type=int,
        default=5,
        help="Requested number of strategies. Defaults to 5.",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("OPENAI_MODEL", DEFAULT_MODEL),
        help=f"Model to use. Defaults to OPENAI_MODEL or {DEFAULT_MODEL}.",
    )
    parser.add_argument(
        "--task-note",
        default="",
        help="Optional non-conflicting computational downstream context.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Write generated strategy text to this path.",
    )
    parser.add_argument(
        "--save-response",
        type=Path,
        help="Write the full API response JSON to this path.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate inputs and print request metadata without calling the API.",
    )
    return parser.parse_args()


def validate_artifact(path: Path) -> int:
    if not path.exists():
        raise SystemExit(f"Artifact does not exist: {path}")
    if not path.is_file():
        raise SystemExit(f"Artifact path is not a file: {path}")

    size = path.stat().st_size
    if size > MAX_ARTIFACT_BYTES:
        raise SystemExit(
            f"Artifact is {size} bytes, which exceeds the 2 MB text-artifact limit: {path}"
        )
    return size


def read_artifact(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_text(encoding="utf-8", errors="replace")
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return text
    if isinstance(value, dict) and isinstance(value.get("output"), list):
        extracted = output_text(value)
        if not extracted.strip():
            raise SystemExit(f"Extraction response contains no output text: {path}")
        return extracted
    return text


def normalize_heading(line: str) -> str:
    heading = line.strip().lstrip("#").strip()
    if heading.startswith("- "):
        heading = heading[2:].strip()
    return heading.rstrip(":").strip()


def artifact_block(kind: str, path: Path) -> str:
    content = read_artifact(path)
    return (
        f"BEGIN_ARTIFACT\n"
        f"artifact_path: {path}\n"
        f"artifact_type: {kind}\n"
        f"content:\n{content}\n"
        f"END_ARTIFACT"
    )


def parse_author_reported_claim(path: Path) -> dict[str, Any] | None:
    lines = read_artifact(path).splitlines()
    starts = [
        index
        for index, line in enumerate(lines)
        if normalize_heading(line) == CLAIM_HEADING
    ]
    if not starts:
        return None
    if len(starts) != 1:
        raise SystemExit(f"Expected exactly one author_reported_claim section: {path}")

    values: dict[str, str] = {}
    saw_source_locations = False
    for line in lines[starts[0] + 1:]:
        stripped = line.strip()
        if stripped == "- source_locations:":
            if saw_source_locations:
                raise SystemExit(
                    f"author_reported_claim contains duplicate source_locations: {path}"
                )
            saw_source_locations = True
            continue
        for label in ("statement", "abstract", "conclusion"):
            prefix = f"- {label}:"
            if not stripped.startswith(prefix):
                continue
            if label in values:
                raise SystemExit(
                    f"author_reported_claim contains duplicate {label}: {path}"
                )
            value = stripped[len(prefix):].strip()
            if not value:
                raise SystemExit(
                    f"author_reported_claim has an empty {label} value: {path}"
                )
            values[label] = value
            break
        if saw_source_locations and all(
            label in values for label in ("statement", "abstract", "conclusion")
        ):
            break

    if not saw_source_locations:
        raise SystemExit(f"author_reported_claim is missing source_locations: {path}")
    missing = [
        label
        for label in ("statement", "abstract", "conclusion")
        if label not in values
    ]
    if missing:
        raise SystemExit(
            f"author_reported_claim is missing: {', '.join(missing)}: {path}"
        )

    statement = values["statement"]
    abstract = values["abstract"]
    conclusion = values["conclusion"]
    if statement.strip("`").casefold() == NOT_STATED:
        return None
    return {
        "statement": statement,
        "source_locations": {"abstract": abstract, "conclusion": conclusion},
        "extraction_artifact": str(path),
    }


def resolve_target(args: argparse.Namespace) -> tuple[str, dict[str, Any] | None]:
    claims = [
        claim
        for path in args.experimental_extraction
        if (claim := parse_author_reported_claim(path)) is not None
    ]
    requested = " ".join(args.target_task.split())
    if claims:
        matches = [
            claim
            for claim in claims
            if " ".join(claim["statement"].split()) == requested
        ]
        if requested and not matches:
            raise SystemExit("--target-task conflicts with the extracted author-reported claim")
        if len(claims) > 1 and len(matches) != 1:
            raise SystemExit("Multiple author-reported claims found; use --target-task to select one exact statement")
        claim = matches[0] if matches else claims[0]
        return claim["statement"], claim
    if not requested:
        raise SystemExit("--target-task is required when no author-reported claim is available")
    return args.target_task, None


def build_prompt(
    args: argparse.Namespace,
    target_statement: str,
    author_claim: dict[str, Any] | None,
) -> str:
    blocks: list[str] = []
    for path in args.experimental_extraction:
        blocks.append(artifact_block("experimental_extraction", path))
    for path in args.paper_decomposition:
        blocks.append(artifact_block("paper_decomposition", path))
    for path in args.general_insight:
        blocks.append(artifact_block("general_insight", path))
    for path in args.paper_extraction:
        blocks.append(artifact_block("paper_extraction", path))

    context = {
        "target_task": target_statement,
        "author_reported_claim": author_claim,
        "material_domain": args.material_domain or None,
        "requested_num_strategies": args.num_strategies,
        "task_note": args.task_note or None,
    }

    return (
        f"{STRATEGY_PROMPT}\n\n"
        f"Generation context:\n{json.dumps(context, indent=2)}\n\n"
        f"Extraction artifacts:\n\n" + "\n\n".join(blocks)
    )


def build_payload(
    args: argparse.Namespace,
    target_statement: str,
    author_claim: dict[str, Any] | None,
) -> dict[str, Any]:
    return {
        "model": args.model,
        "input": [
            {
                "role": "user",
                "content": [{
                    "type": "input_text",
                    "text": build_prompt(args, target_statement, author_claim),
                }],
            }
        ],
    }


from mesa_io import call_openai




def validate_generated_output(text, target_statement, author_claim):
    from strategy_contract import validate_plan
    try:
        tree = ast.parse(text)
        if (len(tree.body) != 1 or not isinstance(tree.body[0], ast.Assign)
                or len(tree.body[0].targets) != 1 or not isinstance(tree.body[0].targets[0], ast.Name)
                or tree.body[0].targets[0].id != "generated_strategies"):
            raise ValueError("Output must assign one literal generated_strategies")
        plan = ast.literal_eval(tree.body[0].value)
        target = plan["target_task"]
        if target.get("statement") != target_statement or target.get("author_reported_claim") != author_claim:
            raise ValueError("Generated strategy changed the authoritative target claim")
        validate_plan(plan, target)
    except (SyntaxError, ValueError, TypeError, KeyError) as exc:
        raise SystemExit(str(exc)) from exc


def main() -> int:
    args = parse_args()

    if args.num_strategies < 1:
        raise SystemExit("--num-strategies must be at least 1.")

    all_paper_artifacts = (
        args.paper_decomposition + args.general_insight + args.paper_extraction
    )
    if not all_paper_artifacts:
        raise SystemExit(
            "At least one paper extraction artifact is required "
            "(--paper-decomposition, --general-insight, or --paper-extraction)."
        )

    artifacts = (
        args.experimental_extraction
        + args.paper_decomposition
        + args.general_insight
        + args.paper_extraction
    )
    sizes = {str(path): validate_artifact(path) for path in artifacts}
    target_statement, author_claim = resolve_target(args)

    if args.dry_run:
        print(
            json.dumps(
                {
                    "target_task": target_statement,
                    "author_reported_claim": author_claim,
                    "material_domain": args.material_domain,
                    "num_strategies": args.num_strategies,
                    "model": args.model,
                    "artifacts": sizes,
                    "api_url": API_URL,
                    "will_call_api": False,
                },
                indent=2,
            )
        )
        return 0

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is not set.")

    payload = build_payload(args, target_statement, author_claim)
    response = call_openai(payload, api_key)

    if args.save_response:
        args.save_response.write_text(json.dumps(response, indent=2), encoding="utf-8")

    text = output_text(response)
    if not text:
        raise SystemExit("No text output found in API response.")
    validate_generated_output(text, target_statement, author_claim)

    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
