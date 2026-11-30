#!/usr/bin/env python3
"""Analyze relaxation trajectories and endpoint structures."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

import numpy as np


ENERGY_KEYS = ("energy", "free_energy", "E", "Energy", "dft_energy", "potential_energy")

# Fixed white background for the overlay PNGs.
OVERLAY_BACKGROUND = "#ffffff"
SEVERITY = {"pass": 0, "warn": 1, "fail": 2}
LARGE_ENERGY_CHANGE_THRESHOLD_EV = 15.0
LATE_FMAX_THRESHOLD_EV_PER_A = 3.0
INITIAL_FMAX_REFERENCE_EV_PER_A = 5.0
EARLY_STEP_FRACTION = 0.2
RMSD_TAIL_FRACTION = 0.25
RMSD_TAIL_DRIFT_THRESHOLD_A = 0.1


def json_default(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    return str(value)


def finite_float(value: Any) -> float | None:
    try:
        out = float(value)
    except Exception:
        return None
    if not math.isfinite(out):
        return None
    return out


def discover_inputs(path: Path) -> dict[str, Path | None]:
    if path.is_file():
        name = path.name.lower()
        if name == "oszicar":
            return {"trajectory": None, "oszicar": path}
        return {"trajectory": path, "oszicar": path.with_name("OSZICAR") if path.with_name("OSZICAR").exists() else None}

    priority = [
        "relax.traj",
        "trajectory.traj",
        "opt.traj",
        "vasprun.xml",
        "vasprun.xml.gz",
        "OUTCAR",
        "XDATCAR",
    ]
    for name in priority:
        candidate = path / name
        if candidate.exists():
            return {"trajectory": candidate, "oszicar": path / "OSZICAR" if (path / "OSZICAR").exists() else None}
    for pattern in ("*.traj", "*.extxyz", "*.xyz", "*.vasp"):
        matches = sorted(path.glob(pattern))
        if matches:
            return {"trajectory": matches[0], "oszicar": path / "OSZICAR" if (path / "OSZICAR").exists() else None}
    oszicar = path / "OSZICAR"
    return {"trajectory": None, "oszicar": oszicar if oszicar.exists() else None}


def read_trajectory(path: Path | None) -> list[Any]:
    if path is None:
        return []
    from ase.io import read

    try:
        frames = read(str(path), index=":")
    except Exception:
        frames = read(str(path), index="-1")
    if isinstance(frames, list):
        return frames
    return [frames]


def parse_oszicar(path: Path | None) -> list[dict[str, Any]]:
    if path is None or not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    pattern = re.compile(r"F=\s*([-+0-9.Ee]+)")
    e0_pattern = re.compile(r"E0=\s*([-+0-9.Ee]+)")
    for line in path.read_text(errors="ignore").splitlines():
        if "F=" not in line and "E0=" not in line:
            continue
        energy = None
        match = pattern.search(line)
        if match:
            energy = finite_float(match.group(1))
        if energy is None:
            match = e0_pattern.search(line)
            if match:
                energy = finite_float(match.group(1))
        if energy is not None:
            rows.append({"step": len(rows), "energy": energy, "source": "OSZICAR"})
    return rows


def get_energy(atoms: Any) -> float | None:
    for key in ENERGY_KEYS:
        if key in getattr(atoms, "info", {}):
            value = finite_float(atoms.info.get(key))
            if value is not None:
                return value
    try:
        return finite_float(atoms.get_potential_energy())
    except Exception:
        return None


def get_fmax(atoms: Any) -> float | None:
    try:
        forces = atoms.get_forces()
    except Exception:
        forces = atoms.arrays.get("forces") if hasattr(atoms, "arrays") else None
    if forces is None:
        return None
    forces = np.asarray(forces, dtype=float)
    if forces.ndim != 2 or forces.shape[1] != 3 or not np.isfinite(forces).all():
        return None
    if len(forces) == 0:
        return None
    return float(np.linalg.norm(forces, axis=1).max())


def apply_mic(delta: np.ndarray, cell: Any, pbc: Any) -> np.ndarray:
    """Wrap displacement vectors with the minimum-image convention.

    An atom that crosses a periodic boundary otherwise looks like a full-cell
    jump and produces false RMSD/displacement spikes. Only periodic directions
    are wrapped; non-periodic ones (e.g. the slab normal) are left untouched."""
    if cell is None or pbc is None:
        return delta
    cell = np.asarray(cell, dtype=float)
    flags = [bool(x) for x in pbc]
    if cell.shape != (3, 3) or not any(flags) or abs(np.linalg.det(cell)) < 1e-8:
        return delta
    frac = delta @ np.linalg.inv(cell)
    for axis in range(3):
        if flags[axis]:
            frac[:, axis] -= np.round(frac[:, axis])
    return frac @ cell


def fixed_indices(atoms: Any) -> list[int]:
    indices: list[int] = []
    for constraint in getattr(atoms, "constraints", []):
        value = getattr(constraint, "index", None)
        if value is None:
            continue
        try:
            indices.extend(int(i) for i in np.asarray(value).ravel())
        except Exception:
            continue
    return sorted(set(i for i in indices if 0 <= i < len(atoms)))


def bottom_indices(atoms: Any, fraction: float) -> list[int]:
    positions = np.asarray(atoms.positions, dtype=float)
    if len(positions) == 0:
        return []
    z = positions[:, 2]
    zmin = float(z.min())
    zmax = float(z.max())
    if zmax <= zmin:
        return list(range(len(atoms)))
    cutoff = zmin + max(0.01, min(1.0, fraction)) * (zmax - zmin)
    out = [int(i) for i, value in enumerate(z) if value <= cutoff]
    return out if len(out) >= min(3, len(atoms)) else list(range(len(atoms)))


def choose_anchor(atoms: Any, mode: str, bottom_fraction: float) -> tuple[str, list[int]]:
    if mode == "none":
        return "none", []
    if mode == "all":
        return "all", list(range(len(atoms)))
    if mode == "fixed":
        return "fixed", fixed_indices(atoms)
    if mode == "bottom":
        return "bottom", bottom_indices(atoms, bottom_fraction)
    fixed = fixed_indices(atoms)
    if fixed:
        return "fixed", fixed
    pbc = [bool(x) for x in getattr(atoms, "pbc", [False, False, False])]
    if len(pbc) >= 2 and pbc[0] and pbc[1]:
        return "bottom", bottom_indices(atoms, bottom_fraction)
    return "all", list(range(len(atoms)))


def kabsch_align(mobile: np.ndarray, target: np.ndarray, anchor: list[int]) -> np.ndarray:
    if not anchor:
        return mobile.copy()
    mob_anchor = mobile[anchor]
    tgt_anchor = target[anchor]
    mob_center = mob_anchor.mean(axis=0)
    tgt_center = tgt_anchor.mean(axis=0)
    mob = mobile - mob_center
    tgt = target - tgt_center
    cov = mob[anchor].T @ tgt[anchor]
    try:
        u, _, vt = np.linalg.svd(cov)
        d = np.sign(np.linalg.det(u @ vt))
        rot = u @ np.diag([1.0, 1.0, d]) @ vt
        return mob @ rot + tgt_center
    except Exception:
        return mobile - mob_center + tgt_center


def displacement_metrics(
    frame: Any,
    reference: Any,
    previous: Any | None,
    anchor: list[int],
) -> dict[str, float | None]:
    if len(frame) != len(reference):
        return {
            "rmsd_to_initial": None,
            "rmsd_step": None,
            "max_disp_to_initial": None,
            "max_disp_step": None,
        }
    pos = np.asarray(frame.positions, dtype=float)
    ref = np.asarray(reference.positions, dtype=float)
    cell = reference.cell.array if hasattr(reference, "cell") else None
    pbc = getattr(reference, "pbc", None)
    aligned = kabsch_align(pos, ref, anchor)
    delta = apply_mic(aligned - ref, cell, pbc)
    out: dict[str, float | None] = {
        "rmsd_to_initial": float(np.sqrt(np.mean(np.sum(delta * delta, axis=1)))),
        "max_disp_to_initial": float(np.linalg.norm(delta, axis=1).max()) if len(delta) else 0.0,
        "rmsd_step": None,
        "max_disp_step": None,
    }
    if previous is not None and len(previous) == len(frame):
        prev = np.asarray(previous.positions, dtype=float)
        prev_cell = previous.cell.array if hasattr(previous, "cell") else None
        prev_pbc = getattr(previous, "pbc", None)
        aligned_prev = kabsch_align(pos, prev, anchor)
        step_delta = apply_mic(aligned_prev - prev, prev_cell, prev_pbc)
        out["rmsd_step"] = float(np.sqrt(np.mean(np.sum(step_delta * step_delta, axis=1))))
        out["max_disp_step"] = float(np.linalg.norm(step_delta, axis=1).max()) if len(step_delta) else 0.0
    return out


def local_minima(energies: list[float | None]) -> list[int]:
    values = [e if e is not None and math.isfinite(e) else None for e in energies]
    out: list[int] = []
    for i in range(1, len(values) - 1):
        left, mid, right = values[i - 1], values[i], values[i + 1]
        if left is None or mid is None or right is None:
            continue
        if mid <= left and mid <= right:
            out.append(i)
    if values and values[-1] is not None:
        out.append(len(values) - 1)
    return sorted(set(out))


def significant_minima(metrics: list[dict[str, Any]], *, energy_prominence: float, rmsd_threshold: float) -> list[int]:
    minima = local_minima([row.get("energy") for row in metrics])
    significant: list[int] = []
    for index in minima:
        if not significant:
            significant.append(index)
            continue
        prev = significant[-1]
        e1 = metrics[prev].get("energy")
        e2 = metrics[index].get("energy")
        r1 = metrics[prev].get("rmsd_to_initial")
        r2 = metrics[index].get("rmsd_to_initial")
        if e1 is None or e2 is None:
            continue
        rmsd_sep = abs((r2 or 0.0) - (r1 or 0.0))
        between = [row.get("energy") for row in metrics[prev:index + 1] if row.get("energy") is not None]
        barrier = max(between) - min(e1, e2) if between else 0.0
        if barrier >= energy_prominence and rmsd_sep >= rmsd_threshold:
            significant.append(index)
    return significant


def build_metrics(frames: list[Any], oszicar_rows: list[dict[str, Any]], anchor_mode: str, bottom_fraction: float) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if frames:
        anchor_source, anchor = choose_anchor(frames[0], anchor_mode, bottom_fraction)
    else:
        anchor_source, anchor = "none", []

    metrics: list[dict[str, Any]] = []
    for index, atoms in enumerate(frames):
        disp = displacement_metrics(atoms, frames[0], frames[index - 1] if index else None, anchor)
        metrics.append({
            "step": index,
            "frame_index": index,
            "energy": get_energy(atoms),
            "fmax": get_fmax(atoms),
            **disp,
            "source": "trajectory",
        })

    if not metrics and oszicar_rows:
        metrics = [
            {
                "step": row["step"],
                "frame_index": None,
                "energy": row["energy"],
                "fmax": None,
                "rmsd_to_initial": None,
                "rmsd_step": None,
                "max_disp_to_initial": None,
                "max_disp_step": None,
                "source": row["source"],
            }
            for row in oszicar_rows
        ]
    elif metrics and oszicar_rows and all(row.get("energy") is None for row in metrics):
        for metric, osz in zip(metrics, oszicar_rows):
            metric["energy"] = osz["energy"]
            metric["energy_source"] = "OSZICAR"

    return metrics, {"anchor_source": anchor_source, "anchor_indices": anchor}


def finite_series(metrics: list[dict[str, Any]], key: str) -> list[float | None]:
    out: list[float | None] = []
    for row in metrics:
        value = row.get(key)
        if value is None:
            out.append(None)
            continue
        value = finite_float(value)
        out.append(value)
    return out


def bond_set(atoms: Any, scale: float) -> set[frozenset[int]]:
    """Covalent-radius bond graph (PBC-aware) as a set of {i, j} pairs."""
    from ase.neighborlist import natural_cutoffs, neighbor_list

    cutoffs = natural_cutoffs(atoms, mult=scale)
    first, second = neighbor_list("ij", atoms, cutoffs)
    return {frozenset((int(a), int(b))) for a, b in zip(first, second) if a != b}


def normal_projection(atoms: Any) -> np.ndarray:
    """Project positions onto the surface normal (a × b); fall back to z."""
    cell = atoms.cell.array if hasattr(atoms, "cell") else None
    pos = np.asarray(atoms.positions, dtype=float)
    if cell is None:
        return pos[:, 2]
    normal = np.cross(cell[0], cell[1])
    norm = float(np.linalg.norm(normal))
    if norm == 0.0:
        return pos[:, 2]
    return pos @ (normal / norm)


def detect_anomalies(frames: list[Any], args: argparse.Namespace) -> dict[str, Any]:
    """Flag 'moved to a weird place' signals: dissociation, new bonds, lift-off.

    These are intent-agnostic. The workflow decides whether a flagged change is
    acceptable (e.g. an intended dissociative adsorption) or a failure."""
    result: dict[str, Any] = {
        "comparable": False,
        "connectivity_changed": False,
        "dissociation_suspected": False,
        "new_bond_suspected": False,
        "n_bonds_removed": 0,
        "n_bonds_added": 0,
        "desorption_suspected": False,
        "max_upward_shift": None,
        "slab_like": False,
    }
    if len(frames) < 2:
        return result
    first, last = frames[0], frames[-1]
    if len(first) != len(last):
        return result
    result["comparable"] = True

    try:
        b0 = bond_set(first, args.bond_scale)
        b1 = bond_set(last, args.bond_scale)
        removed = b0 - b1
        added = b1 - b0
        result["n_bonds_removed"] = len(removed)
        result["n_bonds_added"] = len(added)
        result["dissociation_suspected"] = bool(removed)
        result["new_bond_suspected"] = bool(added)
        result["connectivity_changed"] = bool(removed or added)
    except Exception as exc:  # neighbor list needs a cell; skip gracefully
        result["bond_error"] = str(exc)

    pbc = [bool(x) for x in getattr(first, "pbc", [False, False, False])]
    slab_like = len(pbc) >= 2 and pbc[0] and pbc[1]
    result["slab_like"] = slab_like
    if slab_like:
        shift = normal_projection(last) - normal_projection(first)
        max_up = float(np.max(shift)) if len(shift) else 0.0
        result["max_upward_shift"] = max_up
        result["desorption_suspected"] = max_up > args.desorption_z

    return result


def parse_run_parameters(input_path: Path, trajectory: Path | None) -> dict[str, Any]:
    """Read actual UMA settings first; retain historical VASP input support."""
    search_dir = input_path if input_path.is_dir() else input_path.parent
    out: dict[str, Any] = {"ediffg": None, "nsw": None, "force_threshold": None, "source": None}
    result_path = search_dir / "uma_relax_traj.json"
    if result_path.is_file():
        result = json.loads(result_path.read_text())
        settings = result.get("settings", {}).get("relaxation", {})
        if settings:
            out.update(force_threshold=settings["fmax"], nsw=settings["steps"],
                       n_steps=result.get("results", {}).get("n_steps"), source=result_path.name)
            return out

    def record(ediffg: float | None, nsw: int | None, source: str) -> bool:
        if ediffg is None and nsw is None:
            return False
        out["ediffg"] = ediffg
        out["nsw"] = nsw
        out["force_threshold"] = abs(ediffg) if (ediffg is not None and ediffg < 0) else None
        out["source"] = source
        return True

    # vasprun.xml: <i name="EDIFFG">-5.00e-02</i>, <i type="int" name="NSW">300</i>
    for name in ("vasprun.xml",):
        path = search_dir / name
        if path.exists():
            text = path.read_text(errors="ignore")
            ediffg = re.search(r'name="EDIFFG"[^>]*>\s*([-+0-9.Ee]+)', text)
            nsw = re.search(r'name="NSW"[^>]*>\s*([0-9]+)', text)
            if record(
                finite_float(ediffg.group(1)) if ediffg else None,
                int(nsw.group(1)) if nsw else None,
                name,
            ):
                return out

    for name in ("INCAR", "OUTCAR"):
        path = search_dir / name
        if path.exists():
            text = path.read_text(errors="ignore")
            ediffg = re.search(r"EDIFFG\s*=\s*([-+0-9.Ee]+)", text)
            nsw = re.search(r"NSW\s*=\s*([0-9]+)", text)
            if record(
                finite_float(ediffg.group(1)) if ediffg else None,
                int(nsw.group(1)) if nsw else None,
                name,
            ):
                return out
    return out


def build_verdict(
    diagnosis: dict[str, Any],
    anomalies: dict[str, Any],
    *,
    fmax_threshold: float | None,
    fmax_threshold_source: str,
    final_fmax: float | None,
    nsw: int | None,
    n_ionic_steps: int,
) -> dict[str, Any]:
    """Single automated pass/warn/fail verdict for unattended gating."""
    fail: list[str] = []
    warn: list[str] = []

    converged: bool | None = None
    if final_fmax is not None and fmax_threshold is not None:
        converged = final_fmax <= fmax_threshold
        if not converged:
            fail.append(
                f"final fmax {final_fmax:.3f} > {fmax_threshold:.3f} eV/Å "
                f"({fmax_threshold_source}) — not converged"
            )
    else:
        fail.append("convergence not confirmed (no forces and/or no force criterion available)")

    nsw_reached = bool(nsw is not None and n_ionic_steps >= nsw)
    if nsw_reached and converged is not True:
        fail.append(f"reached NSW step limit ({nsw}) without confirmed force convergence")

    if diagnosis.get("final_energy") is None:
        warn.append("no final energy available")
    if not anomalies.get("comparable") or anomalies.get("bond_error"):
        warn.append("endpoint geometry comparison unavailable or incomplete")
    if not diagnosis.get("energy_monotonic_decrease", True):
        warn.append("energy is not monotonically decreasing")
    if len(diagnosis.get("significant_minima", [])) >= 2:
        warn.append("multiple significant minima — endpoint may be path-dependent")
    for warning in diagnosis.get("guard_warnings", []):
        warn.append(str(warning))

    if anomalies.get("dissociation_suspected"):
        warn.append(f"{anomalies['n_bonds_removed']} bond(s) broke vs initial (possible dissociation)")
    if anomalies.get("new_bond_suspected"):
        warn.append(f"{anomalies['n_bonds_added']} new bond(s) vs initial")
    if anomalies.get("desorption_suspected"):
        warn.append(
            f"max upward shift {anomalies['max_upward_shift']:.2f} Å — possible desorption/lift-off"
        )

    verdict = "fail" if fail else ("warn" if warn else "pass")
    return {
        "verdict": verdict,
        "converged": converged,
        "nsw_reached": nsw_reached,
        "fmax_threshold": fmax_threshold,
        "fmax_threshold_source": fmax_threshold_source,
        "fail_reasons": fail,
        "warn_reasons": warn,
    }


def diagnose(metrics: list[dict[str, Any]], args: argparse.Namespace) -> dict[str, Any]:
    warnings: list[str] = []
    guard_warnings: list[str] = []
    energies = finite_series(metrics, "energy")
    fmax = finite_series(metrics, "fmax")
    rmsd_to_initial = finite_series(metrics, "rmsd_to_initial")
    rmsd_step = finite_series(metrics, "rmsd_step")

    initial_energy = next((value for value in energies if value is not None), None)
    final_energy = next((value for value in reversed(energies) if value is not None), None)
    energy_change_initial_final: float | None = None
    large_energy_change = False
    if initial_energy is not None and final_energy is not None:
        energy_change_initial_final = float(final_energy - initial_energy)
        large_energy_change = abs(energy_change_initial_final) >= LARGE_ENERGY_CHANGE_THRESHOLD_EV
        if large_energy_change:
            guard_warnings.append(
                f"Initial-final energy change {energy_change_initial_final:+.3f} eV exceeds "
                f"{LARGE_ENERGY_CHANGE_THRESHOLD_EV:g} eV; inspect initial/final structures "
                "and trajectory images for abnormal optimization."
            )

    energy_increases: list[dict[str, Any]] = []
    for i in range(1, len(energies)):
        if energies[i] is None or energies[i - 1] is None:
            continue
        delta = float(energies[i] - energies[i - 1])
        if delta > args.energy_increase_threshold:
            energy_increases.append({"step": i, "delta_e": delta})
    if energy_increases:
        warnings.append(f"{len(energy_increases)} energy increases exceed {args.energy_increase_threshold:g} eV.")

    force_spikes: list[dict[str, Any]] = []
    for i in range(1, len(fmax)):
        if fmax[i] is None or fmax[i - 1] is None:
            continue
        delta = float(fmax[i] - fmax[i - 1])
        if delta > args.force_jump_threshold:
            force_spikes.append({"step": i, "delta_fmax": delta})
    if force_spikes:
        warnings.append(f"{len(force_spikes)} max-force jumps exceed {args.force_jump_threshold:g} eV/Å.")

    rmsd_jumps: list[dict[str, Any]] = []
    for i, value in enumerate(rmsd_step):
        if value is not None and value > args.rmsd_jump_threshold:
            rmsd_jumps.append({"step": i, "rmsd_step": float(value)})
    if rmsd_jumps:
        warnings.append(f"{len(rmsd_jumps)} RMSD jumps exceed {args.rmsd_jump_threshold:g} Å.")

    minima = local_minima(energies)
    multi_minima = significant_minima(
        metrics,
        energy_prominence=args.minima_energy_prominence,
        rmsd_threshold=args.minima_rmsd_threshold,
    )
    if len(multi_minima) >= 2:
        warnings.append(f"{len(multi_minima)} significant minima candidates detected.")

    final_fmax = next((value for value in reversed(fmax) if value is not None), None)
    if final_fmax is not None and final_fmax > args.high_final_fmax:
        warnings.append(f"Final Fmax {final_fmax:.3f} eV/Å exceeds {args.high_final_fmax:g} eV/Å.")

    initial_fmax = next((value for value in fmax if value is not None), None)
    early_count = 0
    late_high_fmax_events: list[dict[str, Any]] = []
    if fmax:
        early_count = max(1, min(len(fmax), int(math.ceil(len(fmax) * EARLY_STEP_FRACTION))))
        for i, value in enumerate(fmax):
            if value is None or i < early_count:
                continue
            if value > LATE_FMAX_THRESHOLD_EV_PER_A:
                late_high_fmax_events.append({"step": i, "fmax": float(value)})
    if late_high_fmax_events:
        guard_warnings.append(
            f"{len(late_high_fmax_events)} non-early Fmax values exceed "
            f"{LATE_FMAX_THRESHOLD_EV_PER_A:g} eV/Å; initial Fmax around "
            f"{INITIAL_FMAX_REFERENCE_EV_PER_A:g} eV/Å can be tolerable, but high force later "
            "is a warning sign that needs structural review."
        )

    valid_rmsd = [(i, value) for i, value in enumerate(rmsd_to_initial) if value is not None]
    rmsd_tail: dict[str, Any] = {
        "evaluated": False,
        "converged": None,
        "drift_A": None,
        "threshold_A": RMSD_TAIL_DRIFT_THRESHOLD_A,
        "tail_fraction": RMSD_TAIL_FRACTION,
    }
    if len(valid_rmsd) >= 4:
        tail_count = max(3, int(math.ceil(len(valid_rmsd) * RMSD_TAIL_FRACTION)))
        tail = valid_rmsd[-tail_count:]
        tail_drift = float(tail[-1][1] - tail[0][1])
        rmsd_tail = {
            "evaluated": True,
            "converged": abs(tail_drift) <= RMSD_TAIL_DRIFT_THRESHOLD_A,
            "drift_A": tail_drift,
            "abs_drift_A": abs(tail_drift),
            "threshold_A": RMSD_TAIL_DRIFT_THRESHOLD_A,
            "tail_fraction": RMSD_TAIL_FRACTION,
            "start_step": tail[0][0],
            "end_step": tail[-1][0],
        }
        if not rmsd_tail["converged"]:
            guard_warnings.append(
                f"RMSD-to-initial changes by {tail_drift:+.3f} Å over the final "
                f"{tail_count} usable frames; a normal optimization should show a "
                "late linear-to-flat convergence/plateau region rather than continuing drift."
            )

    warnings.extend(guard_warnings)

    return {
        "warnings": warnings,
        "guard_warnings": guard_warnings,
        "energy_monotonic_decrease": not energy_increases,
        "energy_increases": energy_increases,
        "initial_energy": initial_energy,
        "final_energy": final_energy,
        "energy_change_initial_final": energy_change_initial_final,
        "large_energy_change": large_energy_change,
        "large_energy_change_threshold": LARGE_ENERGY_CHANGE_THRESHOLD_EV,
        "force_spikes": force_spikes,
        "initial_fmax": initial_fmax,
        "initial_fmax_reference": INITIAL_FMAX_REFERENCE_EV_PER_A,
        "late_fmax_threshold": LATE_FMAX_THRESHOLD_EV_PER_A,
        "early_step_fraction": EARLY_STEP_FRACTION,
        "early_step_count": early_count,
        "late_high_fmax_events": late_high_fmax_events,
        "rmsd_jumps": rmsd_jumps,
        "rmsd_tail": rmsd_tail,
        "local_minima": minima,
        "significant_minima": multi_minima,
        "final_fmax": final_fmax,
    }


def select_frames(metrics: list[dict[str, Any]], frame_count: int, diagnosis: dict[str, Any], sample_count: int, top_events: int) -> list[int]:
    if frame_count <= 0:
        return []
    selected = {0, frame_count - 1}
    for idx in np.linspace(0, frame_count - 1, num=min(sample_count, frame_count), dtype=int):
        selected.add(int(idx))
    for key, step_key in (("energy_increases", "step"), ("force_spikes", "step"), ("rmsd_jumps", "step")):
        for event in diagnosis.get(key, [])[:top_events]:
            step = event.get(step_key)
            if isinstance(step, int):
                selected.update(i for i in (step - 1, step, step + 1) if 0 <= i < frame_count)
    for idx in diagnosis.get("local_minima", [])[:top_events]:
        if isinstance(idx, int) and 0 <= idx < frame_count:
            selected.add(idx)
    for idx in diagnosis.get("significant_minima", []):
        if isinstance(idx, int) and 0 <= idx < frame_count:
            selected.add(idx)
    return sorted(selected)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Analyze existing relaxation trajectories; retain one numerical evidence JSON.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--input", required=True, help="Result file or directory containing trajectory/log outputs.")
    parser.add_argument("--outdir", default="calculation_result_analysis", help="Output directory.")
    parser.add_argument("--anchor", choices=["auto", "fixed", "bottom", "all", "none"], default="auto", help="Alignment anchor policy for RMSD.")
    parser.add_argument("--bottom-fraction", type=float, default=0.35, help="Bottom z-fraction used for slab alignment when no FixAtoms are present.")
    parser.add_argument("--sample-count", type=int, default=12, help=argparse.SUPPRESS)
    parser.add_argument("--top-events", type=int, default=6, help=argparse.SUPPRESS)
    parser.add_argument("--energy-increase-threshold", type=float, default=0.05, help=argparse.SUPPRESS)
    parser.add_argument("--force-jump-threshold", type=float, default=2.0, help=argparse.SUPPRESS)
    parser.add_argument("--rmsd-jump-threshold", type=float, default=0.35, help=argparse.SUPPRESS)
    parser.add_argument("--minima-energy-prominence", type=float, default=0.05, help=argparse.SUPPRESS)
    parser.add_argument("--minima-rmsd-threshold", type=float, default=0.4, help=argparse.SUPPRESS)
    parser.add_argument("--high-final-fmax", type=float, default=0.08, help=argparse.SUPPRESS)
    parser.add_argument("--fmax-threshold", type=float, default=None, help="Force convergence criterion (eV/Å) for the verdict. Default: |EDIFFG| from VASP outputs when present, else 0.05.")
    parser.add_argument("--nsw", type=int, default=None, help="Max ionic steps for the verdict. Default: NSW from VASP outputs when present.")
    parser.add_argument("--bond-scale", type=float, default=1.2, help=argparse.SUPPRESS)
    parser.add_argument("--desorption-z", type=float, default=2.5, help=argparse.SUPPRESS)
    parser.add_argument("--render", action="store_true", help="Export optional initial/final endpoint images.")
    parser.add_argument("--no-visual", action="store_true", help="Skip PNG rendering entirely.")
    parser.add_argument("--png-width", type=int, default=1600, help=argparse.SUPPRESS)
    parser.add_argument("--png-height", type=int, default=1100, help=argparse.SUPPRESS)
    parser.add_argument("--visual-review", default=None, help="Review JSON path or - for stdin; can only worsen the numerical verdict.")
    parser.add_argument("--skip-visual-validation", action="store_true", help="Legacy flag; no mandatory visual gate exists.")
    parser.add_argument("--print-full-summary", action="store_true", help="Print the full analysis_summary.json to stdout. Default stdout is compact for batch logs.")
    args = parser.parse_args()

    default_fmax_threshold = 0.05

    input_path = Path(args.input).expanduser().resolve()
    if not input_path.exists():
        raise SystemExit(f"Input does not exist: {input_path}")
    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    discovered = discover_inputs(input_path)
    frames = read_trajectory(discovered["trajectory"])
    oszicar_rows = parse_oszicar(discovered["oszicar"])
    metrics, anchor_info = build_metrics(frames, oszicar_rows, args.anchor, args.bottom_fraction)
    if not metrics:
        raise SystemExit("No trajectory frames or OSZICAR energy rows could be read.")

    diagnosis = diagnose(metrics, args)
    selected = select_frames(metrics, len(frames), diagnosis, args.sample_count, args.top_events)

    run_params = parse_run_parameters(input_path, discovered["trajectory"])
    if args.fmax_threshold is not None:
        fmax_threshold, fmax_threshold_source = args.fmax_threshold, "cli --fmax-threshold"
    elif run_params.get("force_threshold") is not None:
        fmax_threshold = run_params["force_threshold"]
        fmax_threshold_source = f"force criterion from {run_params['source']}"
    else:
        fmax_threshold, fmax_threshold_source = default_fmax_threshold, "default fallback"
    nsw = args.nsw if args.nsw is not None else run_params.get("nsw")
    anomalies = detect_anomalies(frames, args)
    verdict = build_verdict(
        diagnosis,
        anomalies,
        fmax_threshold=fmax_threshold,
        fmax_threshold_source=fmax_threshold_source,
        final_fmax=diagnosis.get("final_fmax"),
        nsw=nsw,
        n_ionic_steps=run_params.get("n_steps") if run_params.get("n_steps") is not None
        else max(0, len(frames) - int(run_params.get("source") == "uma_relax_traj.json")),
    )
    deterministic_verdict = verdict["verdict"]

    # Optional review is evidence, never a mandatory per-endpoint LLM round trip.
    visual = {"status": "not_requested", "review": None, "review_path": None}
    if args.render and not args.no_visual:
        import endpoint_render
        visual["initial_final"] = endpoint_render.render_initial_final_comparison(
            frames, outdir, "initial_final", width=args.png_width, height=args.png_height)
    overall_verdict = deterministic_verdict
    if args.visual_review:
        review_file = None if args.visual_review == "-" else Path(args.visual_review).expanduser().resolve()
        review = json.load(sys.stdin) if review_file is None else json.loads(review_file.read_text())
        if review.get("verdict") not in SEVERITY or not review.get("reason"):
            raise ValueError("Explicit visual review needs pass/warn/fail and a reason")
        visual.update(status="completed", review=review, review_path=str(review_file) if review_file else None)
        overall_verdict = max(deterministic_verdict, review["verdict"], key=SEVERITY.get)

    summary_path = outdir / "analysis_summary.json"
    summary = {
        "status": "ready",
        "verdict": overall_verdict,
        "deterministic_verdict": deterministic_verdict,
        "visual_validation": visual,
        "input": str(input_path),
        "trajectory_input": str(discovered["trajectory"]) if discovered["trajectory"] else None,
        "oszicar_input": str(discovered["oszicar"]) if discovered["oszicar"] else None,
        "frame_count": len(frames),
        "metric_count": len(metrics),
        "anchor": anchor_info,
        "convergence": verdict,
        "run_parameters": run_params,
        "anomalies": anomalies,
        "diagnosis": diagnosis,
        "selected_frames": selected,
        "metrics": metrics,
        "paths": {
            "summary": str(summary_path),
        },
    }
    summary_path.write_text(json.dumps(summary, indent=2, default=json_default))
    if args.print_full_summary:
        print(json.dumps(summary, indent=2, default=json_default))
    else:
        compact = {
            "status": summary["status"],
            "verdict": overall_verdict,
            "deterministic_verdict": deterministic_verdict,
            "visual_status": visual.get("status"),
            "converged": verdict.get("converged"),
            "final_fmax_ev_per_a": diagnosis.get("final_fmax"),
            "fmax_threshold_ev_per_a": fmax_threshold,
            "warn_reasons": verdict.get("warn_reasons", []),
            "fail_reasons": verdict.get("fail_reasons", []),
            "paths": summary["paths"],
        }
        print(json.dumps(compact, indent=2, default=json_default))
    # Non-zero exit on a failing overall verdict so unattended workflows can gate.
    return 3 if overall_verdict == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
