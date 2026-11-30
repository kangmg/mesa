---
name: relax-uma-trajectory
description: Run UMA geometry/cell relaxation or finite-displacement vibrations for recipe-backed catalyst calculations.
---

Read `SKILL/calculation/workflow.md`. Use `scripts/uma.py` in the UMA environment:

```bash
python scripts/uma.py relax --poscar /absolute/POSCAR --workdir /new/attempt
python scripts/uma.py vib --poscar /absolute/relaxed/POSCAR --workdir /new/vibration
```

Defaults: uma-s-1p1, oc20, automatic CUDA/CPU; FIRE, fmax=0.05 eV/Å,
300 steps, geometry-only; vibrations delta=0.01 Å, nfree=2, unfixed atoms.
Use recipe-authorized `--settings file.json` (or `-` for stdin) to override:
`uma` (model/task_name/device), `relaxation` (relax_type/fmax/steps/optimizer/constraints),
or `vibration` (indices/delta/nfree). `--help` lists execution options.
Cell relaxation requires `relax_type: cell`; never infer it from composition.
Explicit FixAtoms constraints are added to POSCAR constraints, not substituted.
Vibration indices are zero-based; partial Cartesian constraints require explicit
scientific revision. No heuristic atom-count gate; bound displacement cost and
GPU concurrency using the recipe and available resources.

Dry-run validates without loading a model or writing files. Each real attempt
uses a new attempt subdirectory within its assigned E directory. Run locally or
wrap the same command in the site's scheduler;
there is no separate controller, scheduler protocol, or output envelope.

Retain the result JSON with settings, input hash, status and numerical diagnostics.
Relaxation also retains relax.traj and relaxed/POSCAR. Vibrations retain one
combined cache containing all displacement forces, without a duplicate frequency
text report. Frequencies and ZPE are in the result JSON. Do not delete failed
attempts or reuse their caches for another configuration.

Nonconvergence exits nonzero and requires analysis/revision. Imaginary modes are
negative signed frequencies in JSON and require assessment before thermochemistry;
successful execution does not imply stable geometry or scientific acceptance.
Analyze relaxation endpoints before downstream energetics; record E/C/P evidence.
This skill owns the former calculate-uma-vibrational-frequencies operation.
