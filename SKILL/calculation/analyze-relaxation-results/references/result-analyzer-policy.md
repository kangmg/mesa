# Relaxation acceptance

Force threshold: explicit CLI → actual UMA settings → historical |EDIFFG| →
0.05 eV/Å. Step limit: explicit CLI → UMA settings → historical NSW.
Use recorded UMA optimizer steps when available; UMA trajectories include the
initial structure and therefore do not equal optimizer steps. Historical VASP
ionic-frame counting remains unchanged.

Nonconvergence or absent force evidence fails. Geometry comparison unavailable
or incomplete warns. A pass covers these numerical checks only, not adsorption
site identity, model applicability or mechanistic proof.

Retained warnings:
- |E_final − E_initial| ≥ 15 eV.
- Post-early fmax > 3 eV/Å; rough initial forces alone are not failure.
- RMSD tail drift > 0.1 Å over the final 25% of usable frames.
- Nonmonotonic energy, multiple significant minima, bond changes and desorption.

Keep each warning's reason. Suspect dissociation, wrong-site migration or slab
reconstruction requires inspection and either explicit caveat, exclusion or
failure. No generic acceptance of all warned endpoints.

analysis_summary.json embeds metrics and original trajectory paths. Optional
--render adds endpoint PNGs; --visual-review ingests a verdict with reason.
No missing-image or missing-LLM-review penalty by default. Explicit reviews
are downgrade-only. Batch --require-visual is an opt-in stricter policy.

Batch records: pass → accepted; warn → accepted-with-caveat (carry named reasons);
fail, invalid/missing verdict or unconfirmed convergence → failed.
Registry exclusions remain excluded. These labels do not replace scientific
triage of structural warnings. Only one readiness JSON is emitted.

A single steps-only continuation requires confirmed max-step nonconvergence,
no extra warnings, complete endpoint geometry comparison without flagged changes,
no adverse explicit visual review, and no prior continuation. Double only steps,
preserve all other settings, and diagnose the new result independently.
