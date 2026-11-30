# MLIP calculation workflow

Read the root workflow and selected project profile. This checkout executes
UMA/MLIP only; do not create or submit VASP jobs. POSCAR is an input structure
format and remains supported.

Run only recipe-backed E tasks with available validated inputs. Use the
plan-assigned execution directory and exact dependency artifacts.
Independent E tasks may run concurrently within resource limits.

- relax-uma-trajectory: structural optimization and trajectories.
- relax-uma-trajectory's `scripts/uma.py vib`: finite-displacement frequencies
  and zero-point energies; assess imaginary modes before thermochemistry.
- analyze-relaxation-results: convergence, geometry, force/energy trends, and
  evidence acceptance.
- balance-reaction-pathway: stoichiometric bookkeeping, not energy evidence.

Keep the bulk optimization -> slab build -> slab optimization -> adsorption
dependency when those operations are required. Treat convergence limits,
imaginary modes, structural failures, and model-domain limitations explicitly.

After an E finishes, use manage-execution-unit. The coordinator aggregates
manage-calculation and manage-procedure. A passed process exit code alone
does not establish scientific validity. Keep numerical outputs and factual
settings; record warnings in the existing diagnosis/analysis JSON rather than
requiring another triage report for every batch.

Do not request DOS, Bader charges, wavefunctions, or charge density from UMA.
A target requiring unsupported quantities must be bounded or revised, not
silently relabeled as proved.
