# MESA Lightweight tool-only baseline

This is the ablation variant of the MESA Lightweight UMA/MLIP research agent.
It provides individual tools for structure modeling, relaxation, vibrational
calculations, result analysis, plotting, and manuscript preparation.
[See the ablation scope](ablation_diagram.md).

## Setup

Use an isolated Codex home when running this checkout alongside full MESA or
the original lightweight version. From the checkout, ask Codex to use
`initialize-mesa`, or review the setup commands in
[DEPENDENCY/README.md](DEPENDENCY/README.md). Preview skill registration with
`bash DEPENDENCY/sync_codex_skills.sh` and add `--apply` to register the skills.

## Run a task

Provide the scientific question, available inputs, UMA settings, execution
limits, and requested outputs. Codex selects the tools and their order.
[alternative_prompt.md](alternative_prompt.md) contains the experiment prompt.
