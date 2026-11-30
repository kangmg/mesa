#!/usr/bin/env python3
"""Role-specific paper extraction prompt and compatibility CLI."""
import sys
from pathlib import Path
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from paper_extraction import run


SECTION_HEADINGS = (
    "author_reported_claim",
    "Material identity",
    "Crystal and structural information",
    "Experimental conditions",
    "Measured properties",
    "Characterization results",
    "Figure-extracted data",
    "Missing information",
)


EXTRACTION_PROMPT = """You are an information extraction system for computational materials research.

Your task is to extract ONLY experimentally reported information that can reduce uncertainty when setting up a DFT calculation.

Return only information explicitly stated, measured, observed, fitted, or reported in the document.

DO NOT:
- generate hypotheses
- propose mechanisms
- infer missing information
- recommend DFT settings
- suggest computational methods
- speculate about atomic structures
- predict properties
- provide interpretations beyond what is explicitly reported
- provide scientific discussion
- provide summaries not directly tied to DFT-relevant information

If a piece of information is not explicitly present in the document, do not mention it.

Extract the following categories when available:

1. author_reported_claim
   - identify exactly one primary scientific claim made by the authors
   - prioritize the claim stated in the abstract and conclusion
   - preserve the authors' causal direction, qualifiers, and scope
   - do not combine separate observations into a stronger claim
   - do not promote coexistence, correlation, or characterization into causation

2. Material identity
   - chemical formula
   - composition
   - stoichiometry
   - dopants
   - impurities

3. Crystal and structural information
   - crystal structure
   - space group
   - lattice parameters
   - atomic positions
   - site occupancies
   - phase information
   - polymorphs
   - defects explicitly identified

4. Experimental conditions
   - synthesis method
   - temperature
   - pressure
   - atmosphere
   - annealing conditions
   - growth conditions

5. Measured properties
   - electronic properties
   - magnetic properties
   - optical properties
   - electrochemical properties
   - mechanical properties
   - thermodynamic properties

6. Characterization results
   - XRD
   - XPS
   - Raman
   - TEM
   - SEM
   - EELS
   - EXAFS
   - XANES
   - neutron scattering
   - other reported characterization data

Inspect all document regions, including body text, tables, figure captions, figure panels, plots, axis labels, tick labels, legends, annotations, microscopy images, spectra, diffraction patterns, schematics, and graphical abstracts.

Explicitly check figures and extract data visible in figures when available:
- values printed in plots or annotations
- axis labels, units, scales, tick values, and plotted quantities
- legend labels and compared samples
- peak positions, binding energies, Raman shifts, diffraction angles, current density, voltage, efficiency, yield, selectivity, time, temperature, pressure, and composition values
- morphology, particle size, dispersion, phase, elemental mapping, or microscopy observations stated in figure labels, captions, or visible annotations

Do not ignore figure-only information. If a value appears only in a figure, report it and identify the figure/panel or nearby caption as evidence when possible.

For each extracted item:
- provide the exact value when available
- provide units when available
- provide the evidence sentence or nearby quotation from the document

Return a concise structured text report, not JSON.

Use these section headings exactly:
- author_reported_claim
- Material identity
- Crystal and structural information
- Experimental conditions
- Measured properties
- Characterization results
- Figure-extracted data
- Missing information

In each section, use bullet points. Include evidence for every bullet point. The "Missing information" section may only contain categories that were searched for but not explicitly reported in the document.

The `author_reported_claim` section must contain exactly this labeled structure:
  - statement: one primary claim on one line, or `Not explicitly stated`
  - source_locations:
    - abstract: the supporting abstract sentence on the same line, or `Not explicitly stated`
    - conclusion: the supporting conclusion sentence on the same line, or `Not explicitly stated`

The `statement` may preserve multiple clauses only when the authors explicitly
present them together as the primary claim. The two source-location entries are
mandatory even when one section does not explicitly state the claim. Do not use
results, figures, background, or cited literature to strengthen the statement
beyond the abstract and conclusion.

Never include hypotheses, recommendations, assumptions, interpretations, or proposed DFT inputs.

When uncertain whether information is explicitly reported or inferred, exclude it."""


def validate_author_reported_claim(text: str) -> None:
    lines = text.splitlines()

    def normalized_heading(line: str) -> str:
        heading = line.strip().lstrip("#").strip()
        if heading.startswith("- "):
            heading = heading[2:].strip()
        return heading

    starts = [
        index
        for index, line in enumerate(lines)
        if normalized_heading(line) == "author_reported_claim"
    ]
    if len(starts) != 1:
        raise SystemExit("Extraction must contain exactly one author_reported_claim section")
    block: list[str] = []
    for line in lines[starts[0] + 1:]:
        if normalized_heading(line) in SECTION_HEADINGS[1:]:
            break
        block.append(line)
    if sum(line.strip() == "- source_locations:" for line in block) != 1:
        raise SystemExit("author_reported_claim must contain one source_locations object")
    for label in ("statement", "abstract", "conclusion"):
        prefix = f"- {label}:"
        values = [
            line.strip()[len(prefix):].strip()
            for line in block
            if line.strip().startswith(prefix)
        ]
        if len(values) != 1 or not values[0]:
            raise SystemExit(f"author_reported_claim must contain exactly one {label} value")


def main():
    return run('experiment', EXTRACTION_PROMPT, validate_author_reported_claim)


if __name__ == "__main__":
    sys.exit(main())
