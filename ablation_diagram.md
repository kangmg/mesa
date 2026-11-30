# MESA Lightweight ablation

The `lightweight` branch preserves the packaged lightweight source snapshot.
This variant removes the built-in research workflow and uses the retained
scientific tools directly.

| Removed | Available in this variant |
| --- | --- |
| Project startup and root/domain workflow guides | Environment and skill setup |
| Paper search, download, extraction, and literature-backed surface proposals | Geometry construction and candidate enumeration from supplied inputs |
| Strategy generation, revision, and outcome classification | UMA geometry relaxation and finite-displacement vibrations |
| Recipe planning, dispatch, E/C/P tracking, and batch evidence gating | Per-run relaxation analysis and bounded continuation |
| Manuscript evidence collection, strategy figure assembly, and citation automation | Direct section drafting, scientific plotting, and DOCX tools |

The lightweight UMA runner, geometric adsorption enumerator, and consolidated
reaction-energy evaluator retain their existing scientific calculations.

```mermaid
flowchart LR
    Brief["Question, inputs, and compute limits"] --> Agent["Codex selects tools"]
    Agent --> Modeling["Structure modeling"]
    Agent --> UMA["UMA calculations"]
    Agent --> Analysis["Analysis and plotting"]
    Agent --> Manuscript["Drafting and DOCX tools"]
```
