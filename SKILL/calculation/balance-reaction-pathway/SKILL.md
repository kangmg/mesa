---
name: balance-reaction-pathway
description: Balance explicit electrochemical CHON pathway states and return reservoir and clean-slab coefficients.
---

# Balance reaction pathways

Read `SKILL/calculation/workflow.md`. From this skill directory:

```python
from tools.main import run
metadata = run("HNO3(g)>*NO3>*NO2>NH3(g)", "ElectroChem")
```

Use this public entry point, not manual balancing. `reference_idx=0` selects
the reference state; aliases ElectroChemical and ElectroChemistry are accepted.
States are separated by `>`, components by `+`; gases require `(g)` and
adsorbates require `*`. Coefficients may be fractional or negative.
At least two nonempty states are required; missing phases are not inferred.

The engine balances C/H/O/N differences with CO(g), H2O(g), NH3(g), and H2(g).
Each output state retains `label`, `raw_state`, `balanced_state`, and
`slab_count = max_ads_count - ads_count`. Each species record has `species`,
`phase` (ADS/GAS), and `coefficient`. Preserve negative reservoir coefficients.
The top-level contract retains task_type, status, reaction_pathway, policy, states.

This is stoichiometric bookkeeping, not energy or potential correction.
Charged species, non-CHON formulas, thermal policies and explicit site labels
are unsupported; do not substitute a proxy.
