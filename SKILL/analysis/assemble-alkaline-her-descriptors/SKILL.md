---
name: assemble-alkaline-her-descriptors
description: Compute bounded alkaline HER thermodynamic descriptors and rankings from corrected endpoint free energies.
---

Read `SKILL/analysis/workflow.md`. Run
`scripts/compute_alkaline_her_descriptors.py --input energies.json --outdir free_energy`.
Input schema: `references/input-schema.md`; accepts motifs+references or
free_energy_records. Require clean, H2O, OH, H, H_OH and H2 surface states,
plus H2/H2O reference free energies in eV. Preserve acceptance and caveats.

Let G0=G(clean), Gw=G(H2O reference), Gh=G(H2 reference):
- ΔG_H2O = G(H2O*)−G0−Gw; ΔG_H+OH = G(H*+OH*)−G0−Gw.
- ΔG_H = G(H*)−G0−Gh/2; ΔG_OH = G(OH*)−G0−(Gw−Gh/2).
- ΔG_H2_ads = G(H2*)−G0−Gh; H2 desorption = −ΔG_H2_ads.

Score = |ΔG_H| + max(ΔG_H2O,0) + max(H2 desorption,0)
+ max(ΔG_OH−offset,0), with default offset=0.5 eV. Lower is a better bounded
descriptor balance, not an overpotential or rate prediction. The input energies
must already include chosen corrections; apply `--h2o-reference-correction-ev`
only when not already included. pH/potential flags record the convention and
do not independently compute missing electrochemical corrections.

Retain only alkaline_her_bookkeeping.json (reference policy, descriptors, ranking
and state table). `--export-tables` additionally writes three CSVs if requested.
Do not claim barriers, current, Tafel slopes, explicit double-layer/OH− physics
or full alkaline HER mechanism from this score. Failed/unknown evidence does
not become accepted because it has a numerical ranking.
