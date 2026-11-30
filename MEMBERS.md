# Team handoff

This is the tool-only ablation of the MESA Lightweight source snapshot (2026-10-13).
See `AGENTS.md` for repository guidance.

Included: current skills, source code, tests, runtime specifications, installation
tools, templates and required packaged assets. Historical project results,
credentials, installed environments, downloaded executables, caches and model
weights are intentionally excluded. References to historical runs in tests or
documentation do not mean those files are bundled.

## First use

1. Copy `DEPENDENCY/.env.example` to `DEPENDENCY/.env` and supply your own keys.
   Never commit or share that file.
2. Review `DEPENDENCY/README.md`. List runtime ownership with
   `python3 DEPENDENCY/tools/mesa_env.py list --skills`.
   `bash DEPENDENCY/bootstrap.sh` prepares the optional bootstrap tooling;
   it does not install every scientific runtime. Install only needed runtimes.
3. Review the UMA runtime instructions under `DEPENDENCY/uma/` and obtain model
   access/weights with your own account. CUDA dependencies must match your machine.
4. Preview skill registration with `bash DEPENDENCY/sync_codex_skills.sh`;
   add `--apply` when ready to register this copy in your own Codex environment.
5. Provide the task and available inputs. Save outputs under `project/<name>/`
   unless the task specifies another location.

Installed-runtime and GPU execution have not been tested on recipients' machines.
Tests requiring historical project archives will be unavailable in this snapshot.
The packaged AdsorbDiff bulk database is retained as an implementation asset;
it is not a previous research run or a trained UMA checkpoint.
