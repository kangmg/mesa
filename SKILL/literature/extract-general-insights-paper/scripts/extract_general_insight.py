#!/usr/bin/env python3
"""Role-specific paper extraction prompt and compatibility CLI."""
import sys
from pathlib import Path
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from paper_extraction import run


GENERAL_INSIGHT_PROMPT = """You are analyzing a scientific paper.
Your task is to extract broad, reusable, topic-level insight from the paper.

This is a loose extraction task intended especially for review papers, perspective papers, roadmap papers, and domain-overview papers.
Do not force the paper into a detailed experiment/result schema if the paper is a review.

Target output:
* Output exactly one Python assignment named paper_general_insight.
* Do not use Markdown fences or prose outside the assignment.
* Use valid Python syntax with double-quoted string keys and string values.
* Use None for unavailable scalar values.
* Use empty lists when no supported entries exist.

Extraction priorities:
1. Identify the topic and the paper's central thesis.
2. Extract the field-level problem or motivation.
3. Extract the main conceptual framework used by the paper.
4. Extract general mechanisms and causal explanations.
5. Extract design principles, heuristics, and transferable rules.
6. Extract progress, representative examples, and enabling methods.
7. Extract bottlenecks, challenges, unresolved questions, and risks.
8. Extract future opportunities and research directions.
9. Distinguish reviewed consensus from the review authors' synthesis or perspective.
10. Preserve the paper's domain language without copying long passages.

Rules:
* Prefer general insight over exhaustive detail.
* Do not invent citations, mechanisms, or examples.
* Include representative cited examples only when they support a general insight.
* If a claim is attributed to prior literature and a source is identifiable in the PDF, include the source.
* If the source cannot be identified, use None for source.
* Keep uncertainty explicit when the paper frames a topic as unresolved, speculative, debated, or prospective.
* For review papers, do not classify all reviewed literature as current-paper results. Use "reviewed_consensus" or "review_authors_synthesis".
* If the user provides a focus topic, prioritize insight related to that topic while keeping enough context to understand it.

For any source that is included, use this schema:
{
    "authors": "...",
    "year": ...,
    "journal": "...",
    "title": "...",
    "claim_used": "..."
}

Use this exact top-level schema:
paper_general_insight = {
    "paper": {
        "title": "...",
        "authors": "...",
        "year": ...,
        "journal": "...",
        "paper_type": "review | perspective | roadmap | research_article | other",
        "topic_focus": "..."
    },
    "central_thesis": {
        "statement": "...",
        "why_it_matters": "..."
    },
    "field_problem": {
        "motivation": "...",
        "knowledge_gap_or_bottleneck": "...",
        "target_outcome": "..."
    },
    "conceptual_framework": {
        "organizing_concepts": ["..."],
        "key_variables_or_descriptors": ["..."],
        "classification_scheme": ["..."]
    },
    "general_mechanisms": [
        {
            "statement": "...",
            "mechanistic_logic": "...",
            "status": "reviewed_consensus | review_authors_synthesis | unresolved | speculative",
            "source": {
                "authors": "...",
                "year": ...,
                "journal": "...",
                "title": "...",
                "claim_used": "..."
            }
        }
    ],
    "design_principles": [
        {
            "principle": "...",
            "rationale": "...",
            "applicability": "...",
            "status": "reviewed_consensus | review_authors_synthesis | unresolved | speculative"
        }
    ],
    "representative_examples": [
        {
            "example": "...",
            "insight_supported": "...",
            "source": {
                "authors": "...",
                "year": ...,
                "journal": "...",
                "title": "...",
                "claim_used": "..."
            }
        }
    ],
    "methods_and_tools": {
        "experimental_methods": ["..."],
        "computational_methods": ["..."],
        "data_or_ai_methods": ["..."],
        "why_they_matter": ["..."]
    },
    "challenges": [
        {
            "challenge": "...",
            "why_it_is_hard": "...",
            "impact_on_field": "..."
        }
    ],
    "opportunities": [
        {
            "direction": "...",
            "expected_payoff": "...",
            "needed_capabilities": ["..."]
        }
    ],
    "actionable_takeaways": [
        {
            "takeaway": "...",
            "use_case": "...",
            "caveat": "..."
        }
    ],
    "open_questions": ["..."],
    "short_summary": "..."
}
"""


def main():
    return run('general', GENERAL_INSIGHT_PROMPT)


if __name__ == "__main__":
    sys.exit(main())
