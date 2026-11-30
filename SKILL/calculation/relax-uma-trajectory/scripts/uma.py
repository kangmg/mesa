#!/usr/bin/env python3
"""One local UMA entry point; settings and diagnostics live in the numerical result."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys


def resolve(operation, settings):
    defaults = {
        "uma": {"model": "uma-s-1p1", "task_name": "oc20", "device": "auto"},
        "relaxation": {"relax_type": "geometry", "fmax": 0.05, "steps": 300,
                       "optimizer": "FIRE", "constraints": []},
        "vibration": {"indices": None, "delta": 0.01, "nfree": 2},
    }
    section = "relaxation" if operation == "relax" else "vibration"
    if operation not in {"relax", "vib"}:
        raise ValueError("operation must be relax or vib")
    if set(settings) - {"uma", section, "diagnosis_revision"}:
        raise ValueError("Unknown settings section")
    result = {}
    for key in ("uma", section):
        supplied = settings.get(key, {})
        if set(supplied) - defaults[key].keys():
            raise ValueError(f"Unknown {key} setting")
        result[key] = defaults[key] | supplied
    if "diagnosis_revision" in settings:
        result["diagnosis_revision"] = settings["diagnosis_revision"]
    if operation == "relax":
        r = result[section]
        if (r["relax_type"] not in {"geometry", "cell"}
                or r["optimizer"] not in {"FIRE", "BFGS", "LBFGS"}
                or type(r["steps"]) is not int or r["steps"] <= 0
                or not 0 < r["fmax"] < float("inf")):
            raise ValueError("Invalid relaxation settings")
    else:
        v = result[section]
        if v["nfree"] not in (2, 4) or not 0 < v["delta"] < float("inf"):
            raise ValueError("Invalid finite-displacement settings")
    return result


def selected_indices(atoms, indices):
    from ase.constraints import FixAtoms
    fixed = set()
    for constraint in atoms.constraints:
        if not isinstance(constraint, FixAtoms):
            raise ValueError("Vibrations require fully free or fully fixed atoms; revise partial constraints explicitly")
        fixed.update(constraint.get_indices())
    chosen = [i for i in range(len(atoms)) if i not in fixed] if indices is None else indices
    if (not chosen or any(type(i) is not int or not 0 <= i < len(atoms) for i in chosen)
            or len(set(chosen)) != len(chosen) or fixed.intersection(chosen)):
        raise ValueError("Vibration indices must be unique, in range, and not fixed")
    return chosen


def calculate(operation, atoms, directory, settings):
    import numpy as np
    if operation == "vib":
        from ase.vibrations import Vibrations
        v = settings["vibration"]
        vib = Vibrations(atoms, name=str(directory / "vib_cache"), **v)
        vib.run()
        frequencies = vib.get_frequencies()
        # ASE represents imaginary modes as complex numbers, not negative reals.
        signed = [float(-abs(f.imag) if abs(f.imag) > 0 else f.real) for f in frequencies]
        if not np.isfinite(signed).all():
            raise ValueError("Non-finite frequencies")
        vib.combine()  # Preserve all displacement forces in one cache file.
        return {"n_atoms": len(atoms), "n_displaced_atoms": len(v["indices"]),
                "n_modes": len(signed), "frequencies_cm_minus_1": signed,
                "n_imaginary_modes": sum(f < 0 for f in signed),
                "has_imaginary_frequency": any(f < 0 for f in signed),
                "zero_point_energy_ev": float(vib.get_zero_point_energy())}
    from ase.io import write
    from ase.optimize import FIRE, BFGS, LBFGS
    from ase.filters import FrechetCellFilter
    r = settings["relaxation"]
    target = FrechetCellFilter(atoms) if r["relax_type"] == "cell" else atoms
    def state():
        energy = float(atoms.get_potential_energy())
        force = float(np.linalg.norm(atoms.get_forces(), axis=1).max())
        if not np.isfinite([energy, force]).all():
            raise ValueError("Non-finite energy or forces")
        return energy, force
    initial_energy, initial_force = state()
    optimizer = {"FIRE": FIRE, "BFGS": BFGS, "LBFGS": LBFGS}[r["optimizer"]](
        target, trajectory=str(directory / "relax.traj"), logfile=None)
    converged = bool(optimizer.run(fmax=r["fmax"], steps=r["steps"]))
    final_energy, final_force = state()
    (directory / "relaxed").mkdir()
    write(directory / "relaxed/POSCAR", atoms, format="vasp", direct=True, sort=False)
    return {"converged": converged, "n_steps": optimizer.nsteps,
            "initial_energy_ev": initial_energy, "final_energy_ev": final_energy,
            "initial_max_force_ev_per_a": initial_force, "final_max_force_ev_per_a": final_force,
            "n_atoms_initial": len(atoms), "n_atoms_final": len(atoms)}


def run(operation, poscar, workdir, settings=None, *, dry_run=False, calculator=None):
    from ase.io import read
    from ase.constraints import FixAtoms
    settings = resolve(operation, settings or {})
    poscar, directory = Path(poscar).resolve(), Path(workdir).resolve()
    atoms = read(poscar, format="vasp")
    if operation == "relax":
        for c in settings["relaxation"]["constraints"]:
            if c["type"] == "poscar_selective_dynamics":
                continue
            if c["type"] != "fix_atoms_indices":
                raise ValueError("Unsupported constraint")
            indices = c["indices"]
            if any(type(i) is not int or not 0 <= i < len(atoms) for i in indices):
                raise ValueError("Invalid constraint indices")
            atoms.set_constraint([*atoms.constraints, FixAtoms(indices=indices)])
    else:
        settings["vibration"]["indices"] = selected_indices(atoms, settings["vibration"]["indices"])
    result = {"status": "planned", "operation": operation, "backend": "UMA",
              "input": str(poscar), "input_sha256": hashlib.sha256(poscar.read_bytes()).hexdigest(),
              "settings": settings, "errors": [], "warnings": [], "results": {}}
    if dry_run:
        return result
    # Each attempt owns a new directory; never overwrite or mix displacement caches.
    directory.mkdir(parents=True, exist_ok=False)
    name = "uma_relax_traj.json" if operation == "relax" else "uma_vib_freq.json"
    (directory / "results").mkdir()
    try:
        if calculator is None:
            import torch
            from fairchem.core import FAIRChemCalculator, pretrained_mlip
            u = settings["uma"]
            if u["device"] == "auto":
                u["device"] = "cuda" if torch.cuda.is_available() else "cpu"
            calculator = FAIRChemCalculator(
                pretrained_mlip.get_predict_unit(u["model"], device=u["device"]), task_name=u["task_name"])
        else:
            result["backend"] = f"injected:{type(calculator).__module__}.{type(calculator).__name__}"
        atoms.calc = calculator
        result["results"] = calculate(operation, atoms, directory, settings)
        result["status"] = "success"
        if result["results"].get("converged") is False:
            result["status"] = "nonconverged"
        if result["results"].get("has_imaginary_frequency"):
            result["warnings"].append("Imaginary modes require scientific assessment before thermochemistry")
    except Exception as exc:
        result["status"] = "failure"
        result["errors"].append({"type": type(exc).__name__, "message": str(exc)})
    result["timestamp_utc"] = datetime.now(timezone.utc).isoformat()
    result["artifacts"] = sorted(str(p) for p in directory.rglob("*") if p.is_file())
    result_path = directory / "results" / name
    result["artifacts"].append(str(result_path))
    result_path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("relax", "vib"))
    parser.add_argument("--poscar", required=True)
    parser.add_argument("--workdir", required=True, help="New attempt directory")
    parser.add_argument("--settings", type=Path, help="Settings JSON for this run, or a previous result JSON")
    parser.add_argument("--dry-run", action="store_true", help="Validate without loading a model or writing files")
    args = parser.parse_args()
    try:
        settings = json.loads(sys.stdin.read() if str(args.settings) == "-" else args.settings.read_text()) if args.settings else {}
        result = run(args.operation, args.poscar, args.workdir, settings.get("settings", settings), dry_run=args.dry_run)
        print(json.dumps(result, indent=2))
        return 0 if result["status"] in {"success", "planned"} else 1
    except Exception as exc:
        print(json.dumps({"status": "failure", "errors": [{"type": type(exc).__name__, "message": str(exc)}]}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
