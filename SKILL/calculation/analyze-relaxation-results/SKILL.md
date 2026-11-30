---
name: analyze-relaxation-results
description: Diagnose existing MLIP relaxation convergence and endpoint anomalies; retain numerical evidence and bounded retry decisions.
---

Read `SKILL/calculation/workflow.md` and
`references/result-analyzer-policy.md` before editing or interpreting nontrivial cases.

Run `scripts/analyze_relaxation_result.py --input RUN_OR_TRAJECTORY --outdir DIR`.
The only default output is analysis_summary.json: convergence, geometry warnings,
per-frame metrics and source paths. It never runs an LLM or writes a review request.
UMA result settings supply force/step limits; explicit --fmax-threshold/--nsw
override them. Historical VASP evidence remains readable, not executable.

Pass means confirmed force convergence without detected warnings, not proof of
the intended adsorption site or mechanism. Fail means nonconvergence or missing
force evidence. Warn requires a named caveat or further inspection; do not silently
promote suspicious geometry into accepted energy evidence.

Use --render for optional red/blue endpoint PNGs. `--visual-review -` accepts an
explicit review from stdin and embeds it in analysis_summary.json; do not create
geometry_review.json or another per-endpoint review sidecar. Reviews contain a
verdict and reason and can only worsen numerical acceptance. Old file inputs work.
No implicit reuse of an old visual_review.json. Inspect suspect structures using
the original trajectory; no duplicate selected-frame file is required.

Optional batch aggregation:
`scripts/gate_calculation_evidence.py --analysis-root DIR --outdir DIR`.
It retains one evidence_readiness_summary.json with records and warning classes.
A completed visual review is required only with --require-visual.
Existing E/C/P consumers may read endpoint summaries directly.

For a clean max-step failure, use `scripts/decide_relaxation_revision.py` with
--summary, --config (UMA result JSON), --restart-poscar and --retry-dir.
It prints one 2×-steps continuation decision; --run executes it in a new directory.
Require complete anomaly checks, no additional warnings, no adverse explicit
review and no prior continuation. Preserve every other scientific setting.
