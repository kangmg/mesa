#!/usr/bin/env python3
"""Role-specific paper extraction prompt and compatibility CLI."""
import sys
from pathlib import Path
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from paper_extraction import run


DECOMPOSITION_PROMPT = """You are analyzing a scientific paper.
Your task is to decompose the paper into a structured knowledge representation.
Target domain is computational chemistry.

Read the full PDF, including abstract, introduction, methods, computational details, results, discussion, conclusions, figures, tables, captions, supporting-information pointers, and references/bibliography.

Important distinctions:

1. Problem
* What question is the paper trying to answer?
* What phenomenon is unexplained?

2. Axioms
* Statements that the authors assume, inherit, or build upon.
* These usually originate from cited literature.
* Do NOT include claims first established in the current paper.
* For every axiom, identify the source paper if available.

3. Hypothesis
* What new prediction or mechanism do the authors propose before presenting results?
* This should be derived from the axioms.

4. Experiment
* What calculations, simulations, measurements, datasets, models, or procedures are performed to test the hypothesis?
* Details in DFT method must be included when reported, including slab modeling method, slab composition and surface facet, supercell size, vacuum, number of layers, fixed layers, adsorption site and coverage, transition-state method, specific code, exchange-correlation functional, pseudopotentials or PAW potentials, plane-wave cutoff, k-point mesh, convergence criteria, dispersion correction, solvation model, spin treatment, charge treatment, finite-temperature corrections, thermodynamic corrections, and any VASP settings.
* Include experimental measurements only when they are directly related to computational proof, computational validation, or computational explanation.

5. Results
* What findings are produced by the current paper?
* Results should contain only claims supported by the current work.
* Do NOT classify prior literature claims as results.
* When experimental measurements are present and computational work explains the experimental hypothesis, separate computational results and experimental results.

6. Conclusion
* What causal mechanism or design principle is established?

Additionally extract integrated_results:
* findings where computation explains experiment
* findings where experiment validates computation
* findings where theory and experiment disagree

Output rules:
* Output exactly one Python assignment named paper_decomposition.
* Do not use Markdown fences or prose outside the assignment.
* Use valid Python syntax with double-quoted string keys and string values.
* Use None only when a value is not available; do not use JSON null.
* Prefer author names over citation numbers.
* Resolve Ref. X into full bibliographic information whenever possible.
* Distinguish clearly between inherited knowledge and newly established knowledge.
* If a source paper cannot be identified, leave source as None.
* Do not invent references.
* Do not summarize loosely; preserve mechanistic details.
* Put entire information; do not abbreviate authors or journal names.

For every cited source use this schema:
{
    "authors": "...",
    "year": ...,
    "journal": "...",
    "title": "...",
    "claim_used": "..."
}

For every result add:
{
    "statement": "...",
    "novelty": "current paper"
}

Use this exact top-level schema:
paper_decomposition = {
    "problem": {
        "question": "...",
        "unexplained_phenomenon": "...",
        "context": "..."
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
                }
            }
        ]
    },
    "hypothesis": {
        "statement": "...",
        "derived_from_axioms": ["..."],
        "proposed_mechanism_or_prediction": "..."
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
            "procedures": ["..."]
        },
        "experimental": {
            "measurements_directly_related_to_computation": ["..."],
            "conditions": ["..."],
            "datasets_or_samples": ["..."]
        }
    },
    "results": {
        "computational_results": [
            {
                "statement": "...",
                "novelty": "current paper"
            }
        ],
        "experimental_results": [
            {
                "statement": "...",
                "novelty": "current paper"
            }
        ],
        "integrated_results": {
            "computation_explains_experiment": [
                {
                    "statement": "...",
                    "novelty": "current paper"
                }
            ],
            "experiment_validates_computation": [
                {
                    "statement": "...",
                    "novelty": "current paper"
                }
            ],
            "theory_experiment_disagree": [
                {
                    "statement": "...",
                    "novelty": "current paper"
                }
            ]
        }
    },
    "conclusion": {
        "causal_mechanism": "...",
        "design_principle": "...",
        "scope_or_limitations": "..."
    }
}

If a list has no supported entries, use an empty list. If a scalar field is not reported, use None."""


def main():
    return run('strategy', DECOMPOSITION_PROMPT)


if __name__ == "__main__":
    sys.exit(main())
