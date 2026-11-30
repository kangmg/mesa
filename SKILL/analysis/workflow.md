# Analysis workflow

Analyze recipe-backed accepted/caveated calculation outputs; do not run new
calculations or promote proxies into proof. Check E manifests, C artifact links,
P coverage, scientific acceptance and terminal missing-evidence records.
Historical DFT evidence must be explicitly attributed and must not be mixed
with MLIP energies without a justified reference convention.

Use analyze-relaxation-results before endpoint energetics.
evaluate-energy-diagram handles compatible energy profiles; correct-dft-energy
handles supported reaction corrections; assemble-alkaline-her-descriptors handles
bounded alkaline HER descriptors. Paper extraction belongs to literature,
quantitative experimental comparison to write-results-section's comparison engine.

OER/NO3RR share energy-record parsing, finite-value/double-count checks and CLI
plumbing in `_shared/energy_records.py`; HER shares evidence labels and table
export. Reaction equations and reference conventions remain in each engine.
Consume the single bookkeeping JSON; table mirrors require explicit export.

Keep units, stoichiometry, references and correction provenance. Flag missing
charge, pH/potential, solvation, isotope/entropy/vibration, kinetic or electronic
evidence. Never substitute electronic energies for free energies, thermodynamics
for kinetics, geometry for DOS/charge, or neutral gas for charged solution states.

For alkaline HER, ΔG_H alone is descriptor-level evidence unless the claim is
explicitly narrowed to H adsorption. Missing water-dissociation, hydroxyl,
electrolyte and kinetic evidence remains missing. Keep accepted, caveated,
exploratory, failed and excluded artifacts distinct in downstream manuscript
evidence and strategy revision.
