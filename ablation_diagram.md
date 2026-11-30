# MESA Lightweight ablation

The control is the original UMA/MLIP-only [lightweight snapshot](https://github.com/kangmg/mesa/tree/lightweight).
The ablation removes MESA's built-in research coordination and leaves the
scientific tools available for direct use. The [review diff](https://github.com/kangmg/mesa/pull/2/files)
shows the changes against that snapshot.

## Repository tree

![Selected paths in the lightweight ablation. Removed paths are red, modified paths are blue, retained paths are green, and added paths are purple.](assets/ablation-tree.svg)

## Original workflow with the cuts marked

The red nodes and cross-ended arrows show removed stages and handoffs. Green
nodes show operations or artifacts available in the ablation.

```mermaid
flowchart TB
    accTitle: Original MESA Lightweight workflow with ablation cuts
    accDescr: Red nodes mark removed research coordination. Green nodes mark available environment setup, scientific tools, raw calculation outputs, and manuscript tools.

    Start["Research workflow guides<br/>Project and domain instructions"]:::removed
    Setup["Environment and skill setup"]:::retained
    Literature["Literature workflow<br/>Search, download, and extraction"]:::removed
    Strategy["Strategy generation and selection"]:::removed
    Recipe["Calculation recipes and dependency plan"]:::removed
    Dispatch["Execution dispatch and E/C/P records"]:::removed
    Tools["Structure modeling, UMA, and analysis"]:::retained
    Results["Structures and numerical outputs"]:::retained
    Gate["Batch evidence readiness and outcome classification"]:::removed
    Refresh["Literature refresh and strategy revision"]:::removed
    Assembly["Manuscript evidence, figure assembly, and citations"]:::removed
    Writing["Direct section drafting and DOCX tools"]:::retained

    Start --x Setup
    Start --x Literature
    Literature --x Strategy
    Strategy --x Recipe
    Recipe --x Dispatch
    Dispatch --x Tools
    Tools --> Results
    Results --x Gate
    Gate --x Refresh
    Refresh --x Strategy
    Gate --x Assembly
    Assembly --x Writing

    classDef removed fill:#fce9eb,stroke:#a83249,color:#68172b,stroke-width:2px;
    classDef retained fill:#e4f4ec,stroke:#2d7559,color:#174333;
```

## Direct tool use in the ablation

```mermaid
flowchart TB
    accTitle: Direct tool use in the MESA Lightweight ablation
    accDescr: Codex chooses tools from five categories based on the task. The diagram shows available choices.

    Task["Task brief<br/>Scientific question, supplied inputs, and compute limits"]
    Agent["Codex chooses tools and their order"]
    Setup["Environment and skill setup"]:::retained
    Model["Bulk, slab, gas, and adsorbate structures"]:::retained
    UMA["UMA relaxation and vibrations"]:::retained
    Analysis["Endpoint checks, energy tables, and plots"]:::retained
    Writing["Section drafting and DOCX tools"]:::retained

    Task --> Agent
    Agent --> Setup
    Agent --> Model
    Agent --> UMA
    Agent --> Analysis
    Agent --> Writing

    classDef retained fill:#e4f4ec,stroke:#2d7559,color:#174333;
```

## Comparison boundary

- The lightweight UMA model and numerical tools provide the scientific
  calculations in both conditions. The treatment is the availability of the
  repository's research coordination, batch gates, and manuscript automation.
- The task brief and compute limits can be held fixed across both conditions.
  Use each checkout's own skill registration. See the [experiment prompt](alternative_prompt.md).
- The [original MESA ablation diagram](https://github.com/kangmg/mesa/blob/ablation/ablation_diagram.md)
  shows the separate comparison for the full UMA/VASP version of MESA.
