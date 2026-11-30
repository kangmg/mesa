# Runtime setup

Use only the runtime required for the requested operation. Setup does not start
research, create project reports or select an active project.

```bash
python DEPENDENCY/tools/mesa_env.py list --skills
python DEPENDENCY/tools/mesa_env.py check --skill build-slab-models
python DEPENDENCY/tools/mesa_env.py doctor --skill relax-uma-trajectory
python DEPENDENCY/tools/mesa_env.py install mesa-modeling
python DEPENDENCY/tools/mesa_env.py smoke mesa-modeling
```

Install/smoke print commands by default; add `--yes` to execute after reviewing
the target environment. The registry is `runtimes.yaml`. Former skill names
resolve to current owners through `SKILL/aliases.json`; retired VASP names fail.

For a fresh machine, `bootstrap.sh` or `bootstrap.ps1` supplies uv and runs the
optional bootstrap check. `bootstrap --install-mamba` installs a local conda
manager; `--install-core --yes` runs the configured core installation recipe.
Existing installations and historical project outputs are never removed here.

UMA and AdsorbDiff remain machine-specific: review their runtime contracts
before installing CUDA packages or obtaining model weights. No scheduler is
required for direct UMA execution. Automatic paper download uses stdlib;
search services are separate optional runtime dependencies.

Credentials live in `.env`; checks report presence, never values. Do not print
credentials or copy them into reports. No environment-wide check is a mandatory
gate for otherwise independent work.

The legacy handoff, non-deterministic profile, status/event and saved runtime-plan
commands are retired. Use scoped check/install/smoke directly. Their sources are
recoverable from `project/mesa_refactor/pre_closure_C_20261011.tar.gz`; existing
initialization reports and installed runtimes remain untouched.
