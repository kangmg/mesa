---
name: build-gas-phase-models
description: Build neutral isolated reference molecules from names or SMILES for downstream UMA relaxation and vibrations.
---

Read `SKILL/modeling/workflow.md`. Run
`scripts/build_gas_phase_model.py --species H2O --outdir structures/gas/H2O`
in the modeling environment. Uses slabuilder's molecule resolver; do not add a
second builder. Species may be a supported name, alias or smiles:SMILES.

Defaults: centered 20×20×21 Å cell, neutral geometry, multiplicity 1.
Explicitly set `--spin-multiplicity` for an open-shell reference; do not infer
spin from formula. Cell dimensions and sanity bounds are configurable via
`--help`. Check atom count, cell fit and minimum intramolecular distance.

Retain POSCAR and metadata with identity, cell, builder provenance, validation,
charge/spin reference and dipole hint. `--write-extxyz` adds an optional structure
copy. Legacy spin/dipole recommendations are reference metadata, not proof that
UMA implements those electronic constraints. Actual calculator capability and
settings belong to the calculation workflow. Do not run calculations or place
the molecule on a slab here.
