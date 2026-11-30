---
name: realize-strategy-figures
description: Prepare figure intents, realize available evidence and write supported captions.
---

# Prepare figure intents, realize available evidence and write supported captions

Read the root workflow and `SKILL/manuscript/workflow.md` when present.
Map figure intents from strategy procedures, realize figures only from available accepted/caveated sources, then caption the actual exports. Use the engines below without an approval pause between stages. A missing figure is reported in the existing figure result, not a new gate report. Captions use public scientific language without internal workflow IDs. Requested manuscript figures default to PNG.

Use `scripts/prepare_figures.py --strategy STRATEGY --recipe-root ROOT
--project-root PROJECT --figure-root FIGURES` for the complete path. It passes
mapping, realization and captions in memory and retains `figure_bundle.json`
plus genuinely new requested exports. `--intent-json` supplies reviewed figure
intents offline; otherwise exact model/prompt matches reuse prior intents and
remap current evidence. `--refresh` regenerates intents explicitly.

Standalone stage CLIs remain available for scoped operations and old artifacts.
Realization references original sources without rewriting evidence. Grounding,
caveats and blockers stay in the bundle (or standalone realization JSON), not Markdown.
Existing PNGs are linked by their original paths, never copied or renamed.
Structure render manifests remain when needed for the renderer handoff. Captioning
is deterministic by default; `--polish` explicitly enables LLM polishing. `--no-llm`
remains supported. `--force` must not delete historical source or export directories.

## Execution tools

- `SKILL/manuscript/figure/realize-strategy-figures/scripts/prepare_figures.py`
- `SKILL/manuscript/figure/realize-strategy-figures/scripts/realize_strategy_figures.py`
- `SKILL/manuscript/figure/map-strategy-figures/scripts/map_strategy_figures.py`
- `SKILL/manuscript/figure/caption-strategy-figures/scripts/caption_strategy_figures.py`

This skill owns the former operations: `map-strategy-figures`, `caption-strategy-figures`. Resolve old names through `SKILL/aliases.json`.
