#!/usr/bin/env python3
"""Run recipe-configured AdsorbDiff sampling; downstream relaxation belongs to UMA."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

DEFAULT_REPO = Path(__file__).resolve().parents[1] / "assets/AdsorbDiff"


def prepare(repo, config, dataset, checkpoint, output, seed, cpu):
    import yaml
    repo, config, dataset, checkpoint, output = [Path(p).resolve() for p in
                                                (repo, config, dataset, checkpoint, output)]
    for path in (repo / "main.py", config, checkpoint):
        if not path.is_file():
            raise FileNotFoundError(path)
    if not dataset.exists():
        raise FileNotFoundError(dataset)
    settings = yaml.safe_load(config.read_text())
    if not isinstance(settings, dict) or "includes" in settings:
        raise ValueError("Supply a complete sampling config without includes")
    settings["dataset"] = [{}]
    settings.pop("val_dataset", None)
    task = settings.setdefault("task", {})
    task.setdefault("relax_dataset", {})["src"] = str(dataset)
    task.setdefault("relax_opt", {})["traj_dir"] = str(output / "samples")
    optim = settings.setdefault("optim", {})
    for key, default in (("batch_size", 1), ("eval_batch_size", 1), ("num_workers", 0)):
        optim.setdefault(key, default)
    command = [sys.executable, str(repo / "main.py"), "--mode", "run-relaxations",
               "--checkpoint", str(checkpoint), "--model.sampling=True", "--seed", str(seed),
               "--run-dir", str(output / "runtime"), "--debug"]
    if cpu:
        command.append("--cpu")
    with checkpoint.open("rb") as handle:
        digest = hashlib.sha256()
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
        checkpoint_hash = digest.hexdigest()
    return {"status": "planned", "method": "AdsorbDiff", "settings": settings,
            "command": command, "seed": seed, "cpu": cpu, "dataset": str(dataset),
            "source_config": str(config), "checkpoint": str(checkpoint),
            "checkpoint_sha256": checkpoint_hash,
            "errors": []}


def run(plan, repo, output):
    import yaml
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    try:
        # The engine needs a YAML path; retain settings once in result JSON instead.
        with tempfile.TemporaryDirectory(prefix="mesa-sampling-") as temporary:
            config = Path(temporary) / "sampling.yml"
            config.write_text(yaml.safe_dump(plan["settings"], sort_keys=False))
            env = dict(os.environ, ADSORBDIFF_SO3_CACHE=str(output / "so3_cache"))
            command = plan["command"] + ["--config-yml", str(config)]
            with (output / "runtime.log").open("w") as log:
                subprocess.run(command, cwd=Path(repo).resolve(), env=env, stdout=log,
                               stderr=subprocess.STDOUT, check=True)
        samples = sorted((output / "samples").rglob("*.traj"))
        if not samples:
            raise RuntimeError("Sampling returned no trajectories")
        from ase.io import read
        import numpy as np
        for path in samples:
            atoms = read(path, index=-1)
            if not len(atoms) or not np.isfinite(atoms.positions).all():
                raise ValueError(f"Invalid sampled endpoint: {path}")
        plan.update(status="success", trajectories=[str(p) for p in samples])
    except Exception as exc:
        plan.update(status="failure")
        plan["errors"].append({"type": type(exc).__name__, "message": str(exc)})
    (output / "sampling.json").write_text(json.dumps(plan, indent=2) + "\n")
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    for name in ("config", "dataset", "checkpoint", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    plan = prepare(args.repo, args.config, args.dataset, args.checkpoint, args.output, args.seed, args.cpu)
    if not args.dry_run:
        plan = run(plan, args.repo, args.output)
    print(json.dumps(plan, indent=2))
    return int(plan["status"] == "failure")


if __name__ == "__main__":
    raise SystemExit(main())
