"""Structure acceptance checks used by clean-slab modeling."""

from __future__ import annotations
import json
from typing import Any
import numpy as np
from ase import Atoms
from ase.constraints import FixAtoms
from slabuilder.structure_checks import check_min_distance


def _json_info(atoms: Atoms, key: str, *, default: Any = None) -> Any:
    raw = atoms.info.get(key)
    if raw is None:
        return default
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return default


def _metadata_indices(record: dict[str, Any] | None, atoms: Atoms) -> list[tuple[str, list[int]]]:
    record = record or {}
    out: list[tuple[str, list[int]]] = []

    source_site = record.get("source_site") or _json_info(atoms, "source_site_json", default=None)
    if isinstance(source_site, dict):
        values = source_site.get("surface_atom_indices") or []
        out.append(("source_site.surface_atom_indices", [int(v) for v in values]))

    ads_meta = record.get("adsorbate_metadata") or _json_info(atoms, "adsorbate_metadata_json", default=None)
    if isinstance(ads_meta, dict):
        values = ads_meta.get("atom_indices") or []
        out.append(("adsorbate_metadata.atom_indices", [int(v) for v in values]))

    site_map = record.get("site_map") or {}
    if isinstance(site_map, dict):
        sites = site_map.get("sites") or []
        for i, site in enumerate(sites):
            if isinstance(site, dict):
                values = site.get("surface_atom_indices") or []
                out.append((f"site_map.sites[{i}].surface_atom_indices", [int(v) for v in values]))
    return out


def validate_structure_packet(
    atoms: Atoms,
    *,
    record: dict[str, Any] | None = None,
    min_distance: float = 0.5,
    max_atoms: int = 200,
) -> dict[str, Any]:
    """Return pass/fail validation checks for a saved structure."""
    checks: list[dict[str, Any]] = []

    def add(name: str, passed: bool, message: str, **extra: Any) -> None:
        checks.append({"name": name, "passed": bool(passed), "message": message, **extra})

    cell = np.array(atoms.get_cell(), dtype=float)
    finite_cell = bool(np.all(np.isfinite(cell)))
    volume = float(abs(np.linalg.det(cell))) if finite_cell else 0.0
    lengths = [float(np.linalg.norm(cell[i])) for i in range(3)] if finite_cell else [0.0, 0.0, 0.0]
    add("cell_finite", finite_cell, "cell matrix is finite")
    add("cell_volume", volume > 1e-8, f"cell volume={volume:.6g} Å^3", volume=volume)
    add("cell_lengths", all(length > 1e-8 for length in lengths), "cell lengths are positive", lengths=lengths)

    check = check_min_distance(atoms, threshold=min_distance)
    add(
        "min_distance",
        check.passed,
        f"min distance {check.min_distance:.3f} Å >= {check.threshold:.3f} Å",
        min_distance=float(check.min_distance),
        threshold=float(check.threshold),
        pair=[check.atom_i, check.atom_j],
    )
    add("atom_count", len(atoms) <= max_atoms, f"{len(atoms)} atoms <= {max_atoms}", n_atoms=len(atoms), max_atoms=max_atoms)

    arrays = getattr(atoms, "arrays", {})
    if "tags" in arrays:
        add("tags_length", len(atoms.get_tags()) == len(atoms), "tags length matches atom count")
    else:
        has_fix_atoms = any(isinstance(constraint, FixAtoms) for constraint in atoms.constraints)
        record_kind = str((record or {}).get("kind") or "").strip().lower()
        clean_slab_like = record_kind == "slab" or (
            has_fix_atoms
            and not (record or {}).get("adsorbate_metadata")
            and not atoms.info.get("adsorbate_metadata_json")
            and not atoms.info.get("slab_atom_count")
        )
        add(
            "tags_present",
            clean_slab_like,
            (
                "tags array missing; allowed for clean slab with FixAtoms"
                if clean_slab_like
                else "tags array missing"
            ),
        )
    if "initial_magmoms" in arrays:
        add(
            "magmoms_length",
            len(atoms.get_initial_magnetic_moments()) == len(atoms),
            "initial_magmoms length matches atom count",
        )
    else:
        add("magmoms_present", True, "initial_magmoms absent; allowed")

    invalid_metadata: list[dict[str, Any]] = []
    for key, indices in _metadata_indices(record, atoms):
        bad = [index for index in indices if index < 0 or index >= len(atoms)]
        if bad:
            invalid_metadata.append({"field": key, "invalid_indices": bad})
    add(
        "metadata_indices",
        not invalid_metadata,
        "metadata atom indices are in range" if not invalid_metadata else "metadata contains out-of-range atom indices",
        invalid=invalid_metadata,
    )

    passed = all(item["passed"] for item in checks)
    return {
        "passed": bool(passed),
        "checks": checks,
    }
