#!/usr/bin/env python3
"""Deterministic lightweight adsorption-candidate enumeration for flat slabs.

This is an explicit bounded fallback. It does not reproduce weighted-alpha
topology or clearance optimization. It identifies upper-surface top sites,
nearest-neighbor bridges, and nearest-neighbor threefold triangles under x/y
periodicity, then places simple upward-oriented adsorbate templates.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
from ase import Atoms
from ase.data import covalent_radii
from ase.io import read, write


ADSORBATE_TEMPLATES: dict[str, tuple[list[str], list[list[float]], int]] = {
    "H": (["H"], [[0.0, 0.0, 0.0]], 0),
    "NO": (["N", "O"], [[0.0, 0.0, 0.0], [0.0, 0.0, 1.17]], 0),
    "NO2": (["O", "N", "O"], [[0.0, 0.0, 0.0], [0.0, 0.0, 1.22], [1.05, 0.0, 1.84]], 0),
    "NO3": (
        ["O", "N", "O", "O"],
        [[0.0, 0.0, 0.0], [0.0, 0.0, 1.27], [1.08, 0.0, 1.90], [-1.08, 0.0, 1.90]],
        0,
    ),
    "NOH": (["N", "O", "H"], [[0.0, 0.0, 0.0], [0.0, 0.0, 1.17], [0.82, 0.0, 1.64]], 0),
    "NH2OH": (
        ["N", "H", "H", "O", "H"],
        [[0.0, 0.0, 0.0], [0.82, 0.0, 0.58], [-0.41, 0.71, 0.58], [0.0, 0.0, 1.43], [0.78, 0.0, 1.98]],
        0,
    ),
    "NH3": (
        ["N", "H", "H", "H"],
        [[0.0, 0.0, 0.0], [0.94, 0.0, 0.36], [-0.47, 0.81, 0.36], [-0.47, -0.81, 0.36]],
        0,
    ),
}


@dataclass(frozen=True)
class Site:
    kind: str
    ensemble: str
    source_atoms: tuple[int, ...]
    fractional_xy: tuple[float, float]
    z: float
    environment: str

    @property
    def signature(self) -> tuple[str, str, str]:
        return self.kind, self.ensemble, self.environment


def parse_slab(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("--slab must be LABEL=PATH")
    label, raw_path = value.split("=", 1)
    path = Path(raw_path)
    if not label or not path.is_file():
        raise argparse.ArgumentTypeError(f"invalid slab specification: {value}")
    return label, path


def minimum_image_delta(frac_a: np.ndarray, frac_b: np.ndarray) -> np.ndarray:
    delta = np.asarray(frac_b, float) - np.asarray(frac_a, float)
    delta[:2] -= np.round(delta[:2])
    return delta


def periodic_distance(frac_a: np.ndarray, frac_b: np.ndarray, cell: np.ndarray) -> float:
    return float(np.linalg.norm(minimum_image_delta(frac_a, frac_b) @ cell))


def site_position(site: Site, cell: np.ndarray) -> np.ndarray:
    xy = np.array([site.fractional_xy[0], site.fractional_xy[1], 0.0]) @ cell
    return np.array([xy[0], xy[1], site.z], float)


def top_layer_indices(atoms: Atoms, tolerance: float) -> list[int]:
    z = atoms.positions[:, 2]
    maximum = float(np.max(z))
    indices = [int(i) for i, value in enumerate(z) if maximum - float(value) <= tolerance]
    if len(indices) < 3:
        raise ValueError(f"upper surface has only {len(indices)} atoms within {tolerance:.3f} Å")
    return indices


def nearest_neighbor_distance(atoms: Atoms, indices: list[int]) -> float:
    frac = atoms.get_scaled_positions(wrap=True)
    cell = np.asarray(atoms.cell)
    values = [periodic_distance(frac[i], frac[j], cell) for i, j in itertools.combinations(indices, 2)]
    values = [value for value in values if value > 1.0e-6]
    if not values:
        raise ValueError("could not determine a surface nearest-neighbor distance")
    return min(values)


def ensemble(symbols: Iterable[str]) -> str:
    return "-".join(sorted(symbols))


def local_environment(
    atoms: Atoms,
    fractional_xy: tuple[float, float],
    z: float,
    surface_indices: list[int],
    cutoff: float,
) -> str:
    cell = np.asarray(atoms.cell)
    frac = atoms.get_scaled_positions(wrap=True)
    center = site_position(Site("x", "x", (), fractional_xy, z, ""), cell)
    counts: dict[str, int] = {}
    for index in surface_indices:
        delta = minimum_image_delta(
            np.array([fractional_xy[0], fractional_xy[1], 0.0]),
            np.array([frac[index, 0], frac[index, 1], 0.0]),
        )
        cart = delta @ cell
        cart[2] = atoms.positions[index, 2] - center[2]
        if float(np.linalg.norm(cart)) <= cutoff:
            symbol = atoms[index].symbol
            counts[symbol] = counts.get(symbol, 0) + 1
    return ",".join(f"{key}{counts[key]}" for key in sorted(counts)) or "none"


def enumerate_sites(
    atoms: Atoms,
    top_tolerance: float,
    neighbor_factor: float,
    environment_factor: float,
) -> tuple[list[Site], dict[str, object]]:
    if not (atoms.pbc[0] and atoms.pbc[1]):
        raise ValueError("the fallback requires periodic x/y slab vectors")
    surface = top_layer_indices(atoms, top_tolerance)
    frac = atoms.get_scaled_positions(wrap=True)
    cell = np.asarray(atoms.cell)
    nn = nearest_neighbor_distance(atoms, surface)
    lower, upper = 0.82 * nn, neighbor_factor * nn
    raw: list[Site] = []

    for index in surface:
        xy = (float(frac[index, 0] % 1.0), float(frac[index, 1] % 1.0))
        z = float(atoms.positions[index, 2])
        raw.append(
            Site(
                "top",
                atoms[index].symbol,
                (index,),
                xy,
                z,
                local_environment(atoms, xy, z, surface, environment_factor * nn),
            )
        )

    neighbor_pairs: set[tuple[int, int]] = set()
    for i, j in itertools.combinations(surface, 2):
        distance = periodic_distance(frac[i], frac[j], cell)
        if lower <= distance <= upper:
            neighbor_pairs.add((i, j))
            center = frac[i] + 0.5 * minimum_image_delta(frac[i], frac[j])
            xy = (float(center[0] % 1.0), float(center[1] % 1.0))
            z = float((atoms.positions[i, 2] + atoms.positions[j, 2]) / 2.0)
            raw.append(
                Site(
                    "bridge",
                    ensemble([atoms[i].symbol, atoms[j].symbol]),
                    (i, j),
                    xy,
                    z,
                    local_environment(atoms, xy, z, surface, environment_factor * nn),
                )
            )

    for i, j, k in itertools.combinations(surface, 3):
        pairs = {(min(i, j), max(i, j)), (min(i, k), max(i, k)), (min(j, k), max(j, k))}
        if not pairs <= neighbor_pairs:
            continue
        delta_j = minimum_image_delta(frac[i], frac[j])
        delta_k = minimum_image_delta(frac[i], frac[k])
        if not lower <= float(np.linalg.norm((delta_k - delta_j) @ cell)) <= upper:
            continue
        center = frac[i] + (delta_j + delta_k) / 3.0
        xy = (float(center[0] % 1.0), float(center[1] % 1.0))
        z = float(np.mean([atoms.positions[i, 2], atoms.positions[j, 2], atoms.positions[k, 2]]))
        raw.append(
            Site(
                "threefold",
                ensemble([atoms[i].symbol, atoms[j].symbol, atoms[k].symbol]),
                (i, j, k),
                xy,
                z,
                local_environment(atoms, xy, z, surface, environment_factor * nn),
            )
        )

    selected: dict[tuple[str, str, str], Site] = {}
    for site in sorted(raw, key=lambda item: (item.kind, item.ensemble, item.environment, item.source_atoms)):
        selected.setdefault(site.signature, site)
    sites = list(selected.values())
    if not sites:
        raise ValueError("site enumeration returned zero sites")
    return sites, {
        "surface_atom_indices": surface,
        "surface_atom_count": len(surface),
        "nearest_neighbor_distance_angstrom": nn,
        "raw_site_count": len(raw),
        "selected_site_count": len(sites),
    }


def clearance_ok(candidate: Atoms, slab_count: int, scale: float) -> bool:
    for adsorbate_index in range(slab_count, len(candidate)):
        distances = candidate.get_distances(adsorbate_index, range(slab_count), mic=True)
        radius = covalent_radii[candidate[adsorbate_index].number]
        thresholds = np.array(
            [scale * (radius + covalent_radii[candidate[i].number]) for i in range(slab_count)]
        )
        if np.any(distances < thresholds):
            return False
    return True


def place_adsorbate(
    slab: Atoms,
    site: Site,
    adsorbate_name: str,
    gap: float,
    overlap_scale: float,
) -> tuple[Atoms, float]:
    symbols, coordinates, binding_index = ADSORBATE_TEMPLATES[adsorbate_name]
    adsorbate = Atoms(symbols, positions=np.asarray(coordinates, float))
    binding_radius = covalent_radii[adsorbate[binding_index].number]
    surface_radius = max(covalent_radii[slab[index].number] for index in site.source_atoms)
    base_height = float(binding_radius + surface_radius + gap)
    anchor = site_position(site, np.asarray(slab.cell))
    for increment in np.arange(0.0, 3.01, 0.10):
        moved = adsorbate.copy()
        target = anchor + np.array([0.0, 0.0, base_height + float(increment)])
        moved.translate(target - moved.positions[binding_index])
        candidate = slab.copy()
        candidate.extend(moved)
        candidate.wrap()
        if clearance_ok(candidate, len(slab), overlap_scale):
            return candidate, base_height + float(increment)
    raise ValueError(f"could not place {adsorbate_name} without initial overlap at {site.signature}")


def canonical_hash(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def site_payload(site: Site, site_id: str) -> dict[str, object]:
    return {
        "site_id": site_id,
        "site_kind": site.kind,
        "ensemble": site.ensemble,
        "source_atoms": list(site.source_atoms),
        "fractional_xy": list(site.fractional_xy),
        "z_angstrom": site.z,
        "local_environment": site.environment,
    }


def run(args: argparse.Namespace) -> dict[str, object]:
    if not sys.platform.startswith("linux"):
        raise RuntimeError(
            "place-adsorbates-with-mjs-lightweight is Linux-only; on Windows use "
            "place-adsorbates-with-mjs for weighted-alpha P0/P1/P2 extraction"
        )
    limit = getattr(args, "max_candidates", 4)
    if limit < 1:
        raise ValueError("max-candidates must be positive")
    choices = {}
    labels = [label for label, _ in args.slab]
    if len(set(labels)) != len(labels):
        raise ValueError("slab labels must be unique")
    for raw in getattr(args, "site", []):
        label, kind, ensemble_name = raw.split(":")
        if label not in labels:
            raise ValueError(f"unknown slab label: {label}")
        choice = (kind, ensemble_name)
        if choice not in choices.setdefault(label, []):
            choices[label].append(choice)
        if len(choices[label]) > limit:
            raise ValueError(f"site choices exceed max-candidates for {label}")
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError("output must be empty; preserve earlier candidates in their original attempt")
    candidate_dir = output / "candidates"
    requested_adsorbates = [item.strip() for item in args.adsorbates.split(",") if item.strip()]
    if not requested_adsorbates or not labels or len(set(requested_adsorbates)) != len(requested_adsorbates):
        raise ValueError("require nonempty slabs and unique nonempty adsorbates")
    unknown = sorted(set(requested_adsorbates) - set(ADSORBATE_TEMPLATES))
    if unknown:
        raise ValueError(f"unsupported adsorbates: {', '.join(unknown)}")

    slabs_payload: list[dict[str, object]] = []
    candidates_payload: list[dict[str, object]] = []
    coverage: dict[str, dict[str, int]] = {}
    for label, path in args.slab:
        slab = read(path)
        source_pbc = [bool(value) for value in slab.pbc]
        slab.pbc = (True, True, False)
        sites_first, metadata = enumerate_sites(
            slab, args.top_layer_tolerance, args.neighbor_factor, args.environment_factor
        )
        if label in choices:
            selected = []
            for choice in choices[label]:
                match = next((s for s in sites_first if (s.kind, s.ensemble) == choice), None)
                if match is None:
                    raise ValueError(f"unavailable site choice for {label}: {choice}")
                selected.append(match)
        else:
            # Round-robin site kinds, not an unbounded environment cross-product.
            groups = [[s for s in sites_first if s.kind == kind]
                      for kind in ("top", "bridge", "threefold")]
            selected = [s for row in itertools.zip_longest(*groups) for s in row if s is not None][:limit]
        sites_first = selected
        metadata["selected_site_count"] = len(selected)
        first_serial = [site_payload(site, f"{label}-S{index:03d}") for index, site in enumerate(sites_first, 1)]

        slabs_payload.append(
            {
                "surface_id": label,
                "source_path": str(path.resolve()),
                "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "formula": slab.get_chemical_formula(),
                "atom_count": len(slab),
                "cell_angstrom": np.asarray(slab.cell).tolist(),
                "source_pbc": source_pbc,
                "effective_pbc": [True, True, False],
                "enumeration": metadata,
                "sites": first_serial,
            }
        )
        coverage[label] = {}
        for site_index, site in enumerate(sites_first, 1):
            site_id = f"{label}-S{site_index:03d}"
            for adsorbate_name in requested_adsorbates:
                candidate, height = place_adsorbate(
                    slab, site, adsorbate_name, args.gap, args.overlap_scale
                )
                candidate_id = f"{label}-{adsorbate_name}-{site_index:03d}"
                if len(candidate) != len(slab) + len(ADSORBATE_TEMPLATES[adsorbate_name][0]):
                    raise RuntimeError(f"atom-count mismatch for {candidate_id}")
                if candidate.get_chemical_symbols()[: len(slab)] != slab.get_chemical_symbols():
                    raise RuntimeError(f"slab composition/order changed for {candidate_id}")
                scaled = candidate.get_scaled_positions(wrap=True)
                if np.any(scaled[:, :2] < -1.0e-10) or np.any(scaled[:, :2] >= 1.0 + 1.0e-10):
                    raise RuntimeError(f"candidate lies outside the wrapped x/y cell: {candidate_id}")
                path_out = candidate_dir / f"{candidate_id}.vasp"
                candidate_dir.mkdir(parents=True, exist_ok=True)
                write(path_out, candidate, format="vasp", direct=True, sort=False)
                key = f"{adsorbate_name}:{site.kind}:{site.ensemble}"
                coverage[label][key] = coverage[label].get(key, 0) + 1
                candidates_payload.append(
                    {
                        "candidate_id": candidate_id,
                        "surface_id": label,
                        "adsorbate": adsorbate_name,
                        "binding_atom_index_in_adsorbate": ADSORBATE_TEMPLATES[adsorbate_name][2],
                        "site_id": site_id,
                        "site_kind": site.kind,
                        "ensemble": site.ensemble,
                        "local_environment": site.environment,
                        "placement_height_angstrom": height,
                        "structure_path": str(path_out),
                        "structure_sha256": hashlib.sha256(path_out.read_bytes()).hexdigest(),
                    }
                )

    for label, values in coverage.items():
        slab_sites = next(item["sites"] for item in slabs_payload if item["surface_id"] == label)
        expected_classes = {(site["site_kind"], site["ensemble"]) for site in slab_sites}
        for adsorbate in requested_adsorbates:
            observed_classes = {
                tuple(key.split(":", 2)[1:])
                for key, count in values.items()
                if key.startswith(f"{adsorbate}:") and count > 0
            }
            if observed_classes != expected_classes:
                raise RuntimeError(f"incomplete site-class coverage for {adsorbate} on {label}")

    deterministic_core = {
        "slabs": slabs_payload,
        "candidates": [
            {key: value for key, value in item.items() if key not in {"structure_path", "structure_sha256"}}
            for item in candidates_payload
        ],
        "coverage": coverage,
    }
    payload = {
        "schema_version": "1.0",
        "method": "lightweight_periodic_surface_graph_v1",
        "script_path": str(Path(__file__).resolve()),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": "Upper-surface geometric top, nearest-neighbor bridge, and threefold enumeration.",
        "limitations": [
            "This fallback does not reproduce weighted-alpha topology or clearance optimization.",
            "Local-environment signatures are deterministic geometric classes, not full crystallographic symmetry labels.",
            "Adsorbate templates are unrelaxed initial guesses with one deterministic binding mode per chemical state.",
        ],
        "parameters": {
            "top_layer_tolerance_angstrom": args.top_layer_tolerance,
            "neighbor_factor": args.neighbor_factor,
            "environment_factor": args.environment_factor,
            "gap_angstrom": args.gap,
            "overlap_scale": args.overlap_scale,
            "adsorbates": requested_adsorbates,
            "max_candidates_per_slab_adsorbate": limit,
            "site_choices": choices,
        },
        "validation": {
            "periodic_xy": "pass",
            "atom_count_and_slab_composition": "pass",
            "candidates_inside_wrapped_xy_cell": "pass",
            "selected_site_class_coverage": "pass",
            "nonzero_adsorbate_coverage": "pass",
            "initial_overlap_check": "pass",
            "determinism_sha256": canonical_hash(deterministic_core),
        },
        "slabs": slabs_payload,
        "candidate_count": len(candidates_payload),
        "coverage": coverage,
        "candidates": candidates_payload,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "candidate_index.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slab", action="append", required=True, type=parse_slab, help="LABEL=PATH; repeat")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--adsorbates", default="NO3,NO2,NO,NOH,NH2OH,NH3,H")
    parser.add_argument("--max-candidates", type=int, default=4)
    parser.add_argument("--site", action="append", default=[], metavar="LABEL:KIND:ENSEMBLE",
                        help="Ranked site choices from literature; one representative per choice, no report required")
    parser.add_argument("--top-layer-tolerance", type=float, default=0.45)
    parser.add_argument("--neighbor-factor", type=float, default=1.12)
    parser.add_argument("--environment-factor", type=float, default=1.55)
    parser.add_argument("--gap", type=float, default=0.25)
    parser.add_argument("--overlap-scale", type=float, default=0.65)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = run(args)
    print(
        json.dumps(
            {
                "candidate_index": str((args.output / "candidate_index.json").resolve()),
                "candidate_count": payload["candidate_count"],
                "determinism_sha256": payload["validation"]["determinism_sha256"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
