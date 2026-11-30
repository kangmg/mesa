"""Gas/reference molecule construction; surface placement belongs to the dedicated placement skills."""

from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from ase import Atoms
from ase.build import molecule as ase_molecule
from slabuilder.config import ADSORBATE_BINDING_ATOMS, ADSORBATE_SMILES, AUTOADSORBATE_ATTACK_ATOMS, AUTOADSORBATE_FIRST_ADSORBATES, RADICAL_ADSORBATES


def _orient_binding_atom_down(mol: Atoms) -> Atoms:
    """Reorient a molecule so the binding atom (index 0) faces the surface.

    Translates the binding atom to the origin, then rigidly rotates the
    molecule so the sum of unit vectors toward the binding atom's BONDED
    neighbors points along +z. Pointing the bonded framework up is the
    lone-pair-down heuristic: for methanol-O the C and H neighbors tilt up
    symmetrically (a plain centroid rotation leaves the hydroxyl H ~0.3 A
    below the oxygen); for NH3-N the hydrogens form the upright umbrella; for
    diatomics the bond aligns exactly with z. When the neighbor sum is
    degenerate (linear symmetric CO2 bound through the central C) the
    molecular axis is laid flat instead, so no terminal atom points into the
    surface. The old z-flip-only logic let tilted RDKit conformers put the
    wrong atom closest to the surface.
    """
    mol = mol.copy()
    mol.positions -= mol.positions[0].copy()
    if len(mol) == 1:
        return mol

    from ase.data import covalent_radii

    radii = covalent_radii[mol.numbers]
    deltas = mol.positions[1:]
    distances = np.linalg.norm(deltas, axis=1)
    cutoffs = 1.25 * (radii[0] + radii[1:]) + 1e-6
    bonded = deltas[(distances > 1e-3) & (distances <= cutoffs)]
    if len(bonded) == 0:
        bonded = deltas  # no covalent neighbor found: fall back to all atoms

    direction = (bonded / np.linalg.norm(bonded, axis=1)[:, None]).sum(axis=0)
    norm = float(np.linalg.norm(direction))
    if norm > 0.05:
        mol.rotate(direction, (0.0, 0.0, 1.0), center=(0.0, 0.0, 0.0))
    else:
        # Symmetric/linear about the binding atom: lay the long axis in-plane.
        extents = np.linalg.norm(deltas, axis=1)
        axis = deltas[int(np.argmax(extents))]
        if float(np.linalg.norm(axis)) > 1e-3:
            mol.rotate(axis, (1.0, 0.0, 0.0), center=(0.0, 0.0, 0.0))
    return mol


def _expected_binding_element(adsorbate: str) -> str | None:
    """Configured binding element for a known adsorbate label, if any."""
    token = str(adsorbate or "").strip()
    for key in (token, token.upper(), token.lower()):
        if key in ADSORBATE_BINDING_ATOMS:
            return str(ADSORBATE_BINDING_ATOMS[key])
    return None


def _ensure_binding_atom_first(mol: Atoms, expected: str | None) -> Atoms:
    """Permute the molecule so the expected binding element sits at index 0.

    Index 0 is the binding-atom contract used by every placement path. When a
    builder returns a different leading element (e.g. an O-marked surrogate for
    NO, which must bind N-down), move the first atom of the expected element to
    the front and re-orient. No-op when already correct or when the expected
    element is absent.
    """
    if not expected or len(mol) == 0 or mol[0].symbol == expected:
        return mol
    symbols = mol.get_chemical_symbols()
    try:
        target = symbols.index(expected)
    except ValueError:
        return mol
    order = [target] + [i for i in range(len(mol)) if i != target]
    reordered = mol[order]
    reordered.info.update(mol.info)
    reordered.info["binding_atom_reordered"] = True
    return _orient_binding_atom_down(reordered)


def _set_adsorbate_build_info(
    atoms: Atoms,
    *,
    builder: str,
    adsorbate_input: str | None = None,
    smiles: str | None = None,
    smiles_source: str | None = None,
    surrogate_smiles: str | None = None,
    fallback_reason: str | None = None,
) -> Atoms:
    """Attach builder provenance to an adsorbate geometry."""
    atoms = atoms.copy()
    atoms.info["adsorbate_builder"] = builder
    if adsorbate_input:
        atoms.info["adsorbate_input"] = adsorbate_input
    if smiles:
        atoms.info["adsorbate_smiles"] = smiles
        atoms.info["smiles"] = smiles
    if smiles_source:
        atoms.info["adsorbate_smiles_source"] = smiles_source
    if surrogate_smiles:
        atoms.info["adsorbate_surrogate_smiles"] = surrogate_smiles
        atoms.info["surrogate_smiles"] = surrogate_smiles
    if fallback_reason:
        atoms.info["adsorbate_fallback_reason"] = fallback_reason
    return atoms


@dataclass(frozen=True)
class SmilesResolution:
    smiles: str | None
    source: str | None = None
    error: str | None = None


def resolve_adsorbate_smiles(adsorbate: str) -> SmilesResolution:
    """Resolve an adsorbate label, raw SMILES, or OPSIN name to SMILES.

    Resolution order:
    1. Explicit ``smiles:<SMILES>`` input.
    2. Local aliases from ``config.ADSORBATE_SMILES``.
    3. Raw RDKit-parseable SMILES.
    4. OPSIN/py2opsin chemical-name conversion.
    """
    token = adsorbate.strip()
    if not token:
        return SmilesResolution(None)

    if token.lower().startswith("smiles:"):
        smiles = token.split(":", 1)[1].strip()
        return SmilesResolution(smiles or None, "input_smiles" if smiles else None)

    for key in (token, token.upper(), token.lower()):
        if key in ADSORBATE_SMILES:
            return SmilesResolution(ADSORBATE_SMILES[key], "configured_alias")

    try:
        from rdkit import Chem
        from rdkit import RDLogger
    except ImportError:
        Chem = None

    if Chem is not None:
        RDLogger.DisableLog("rdApp.error")
        try:
            mol = Chem.MolFromSmiles(token)
        finally:
            RDLogger.EnableLog("rdApp.error")
        if mol is not None:
            return SmilesResolution(Chem.MolToSmiles(mol), "raw_smiles")

    try:
        from slabuilder.opsin import name_to_smiles
    except Exception as exc:
        return SmilesResolution(None, error=f"OPSIN unavailable: {exc}")

    smiles, error = name_to_smiles(token)
    if smiles:
        return SmilesResolution(smiles, "opsin")

    return SmilesResolution(None, error=error)


def _has_known_smiles_label(adsorbate: str) -> bool:
    """Return True if adsorbate is a configured SMILES alias."""
    token = adsorbate.strip()
    return any(key in ADSORBATE_SMILES for key in (token, token.upper(), token.lower()))


def _should_try_autoadsorbate_first(adsorbate: str, smiles: str | None) -> bool:
    """Decide whether to prefer AutoAdsorbate over ASE/manual geometry tables."""
    if not smiles:
        return False

    token = adsorbate.strip()
    if token.lower().startswith("smiles:"):
        return True

    if any(key in AUTOADSORBATE_FIRST_ADSORBATES for key in (token, token.upper(), token.lower())):
        return True

    # Raw RDKit-parseable SMILES, not a configured label.
    return not _has_known_smiles_label(adsorbate)


def _marked_smiles_candidates(smiles: str) -> list[str]:
    """Return AutoAdsorbate-compatible surrogate-SMILES candidates."""
    if smiles.startswith("Cl") or smiles.startswith("S1S"):
        return [smiles]

    candidates: list[str] = []
    try:
        from autoadsorbate import get_marked_smiles
        candidates = get_marked_smiles([smiles], attack_atoms=list(AUTOADSORBATE_ATTACK_ATOMS))
    except Exception:
        candidates = []

    # AutoAdsorbate can still build an unmarked SMILES. In that case the
    # first atom becomes the fallback binding atom.
    unique: list[str] = []
    for candidate in candidates or [smiles]:
        if candidate not in unique:
            unique.append(candidate)
    return unique


def _strip_surrogate_markers(atoms: Atoms) -> Atoms:
    """Remove AutoAdsorbate marker atoms while keeping the binding atom first."""
    if len(atoms) >= 1 and atoms[0].symbol == "Cl":
        stripped = atoms[1:].copy()
    elif len(atoms) >= 2 and atoms[0].symbol == "S" and atoms[1].symbol == "S":
        stripped = atoms[2:].copy()
    else:
        stripped = atoms.copy()

    if len(stripped) == 0:
        raise ValueError("Surrogate SMILES did not leave any real adsorbate atoms.")

    # Same centroid-up orientation as every other builder, so a tilted RDKit
    # conformer cannot leave a non-binding atom below the binding atom.
    return _orient_binding_atom_down(stripped)


def _heavy_atom_formula(symbols) -> dict[str, int]:
    """Element counts excluding hydrogen (conformer H counts are RDKit's job)."""
    counts: dict[str, int] = {}
    for symbol in symbols:
        if symbol != "H":
            counts[symbol] = counts.get(symbol, 0) + 1
    return counts


def _smiles_heavy_atom_formula(smiles: str) -> dict[str, int] | None:
    """Heavy-atom composition implied by a SMILES string, or None if unparsable."""
    try:
        from rdkit import Chem
    except ImportError:
        return None
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    return _heavy_atom_formula(atom.GetSymbol() for atom in mol.GetAtoms())


def _build_adsorbate_atoms_from_smiles(
    smiles: str,
    *,
    adsorbate_input: str | None = None,
    smiles_source: str | None = None,
    binding_element: str | None = None,
) -> Atoms:
    """Build an adsorbate from SMILES through AutoAdsorbate/RDKit.

    Surrogate candidates are tried in marker order, but when a
    ``binding_element`` is configured (e.g. NO must bind N-down) the first
    candidate whose stripped binding atom matches that element wins. The global
    ``attack_atoms`` priority alone picks the wrong end for such species (its
    O-before-N order would bind NO through oxygen). When no candidate matches,
    the first buildable one is used and the mismatch recorded as
    ``fallback_reason``.
    """
    try:
        from autoadsorbate import Fragment
    except ImportError as exc:
        raise ImportError(
            "SMILES-based adsorbate generation requires autoadsorbate and rdkit."
        ) from exc

    expected_formula = _smiles_heavy_atom_formula(smiles)
    last_error: Exception | None = None
    fallback: tuple[Atoms, str] | None = None
    for surrogate_smiles in _marked_smiles_candidates(smiles):
        try:
            fragment = Fragment(
                input=surrogate_smiles,
                to_initialize=10,
                random_seed=2104,
                prune_rms_thresh=0.5,
            )
            atoms = _strip_surrogate_markers(fragment.get_conformer(0))
        except Exception as exc:
            last_error = exc
            continue
        if expected_formula is not None:
            built = _heavy_atom_formula(atoms.get_chemical_symbols())
            if built != expected_formula:
                # Surrogate marking mangled the species (e.g. "N=O" -> "O"
                # rebuilt as water). Never return a different molecule.
                last_error = ValueError(
                    f"surrogate {surrogate_smiles!r} built {built}, expected "
                    f"{expected_formula} from SMILES {smiles!r}"
                )
                continue
        if binding_element and atoms[0].symbol != binding_element:
            if fallback is None:
                fallback = (atoms, surrogate_smiles)
            continue
        return _set_adsorbate_build_info(
            atoms,
            builder="autoadsorbate",
            adsorbate_input=adsorbate_input,
            smiles=smiles,
            smiles_source=smiles_source,
            surrogate_smiles=surrogate_smiles,
        )

    if fallback is not None:
        atoms, surrogate_smiles = fallback
        return _set_adsorbate_build_info(
            atoms,
            builder="autoadsorbate",
            adsorbate_input=adsorbate_input,
            smiles=smiles,
            smiles_source=smiles_source,
            surrogate_smiles=surrogate_smiles,
            fallback_reason=(
                f"no surrogate candidate bound through configured element "
                f"{binding_element!r}; using {atoms[0].symbol!r}"
            ),
        )

    raise ValueError(f"Could not build adsorbate from SMILES {smiles!r}: {last_error}")


def _try_build_adsorbate_atoms_from_smiles(
    smiles: str,
    *,
    adsorbate_input: str | None = None,
    smiles_source: str | None = None,
    binding_element: str | None = None,
) -> tuple[Atoms | None, str | None]:
    """Try AutoAdsorbate and return ``(atoms, error_reason)`` without raising."""
    try:
        return _build_adsorbate_atoms_from_smiles(
            smiles,
            adsorbate_input=adsorbate_input,
            smiles_source=smiles_source,
            binding_element=binding_element,
        ), None
    except Exception as exc:
        return None, str(exc)


def _build_single_atom_adsorbate(adsorbate: str) -> Atoms | None:
    # Single atoms
    single_atoms = {"O", "N", "C", "S", "H"}
    if adsorbate in single_atoms:
        return _set_adsorbate_build_info(
            Atoms(adsorbate, positions=[[0, 0, 0]]),
            builder="manual",
            adsorbate_input=adsorbate,
        )
    return None


def _build_binding_override_adsorbate(adsorbate: str) -> Atoms | None:
    # Molecules where ASE's atom ordering doesn't put the binding atom first.
    # Explicitly define the correct geometry (binding atom at index 0, z=0).
    binding_overrides: dict[str, Atoms] = {
        # C-down convention: C (index 0) binds to surface, O points up.
        # ASE molecule("CO") has O at index 0, which is wrong for C-down.
        "CO": Atoms("CO", positions=[[0, 0, 0], [0, 0, 1.15]]),
        # N-down convention. The SMILES path cannot be trusted here:
        # autoadsorbate's get_marked_smiles("N=O") collapses to "O", which
        # silently builds WATER instead of nitric oxide.
        "NO": Atoms("NO", positions=[[0, 0, 0], [0, 0, 1.154]]),
    }
    if adsorbate in binding_overrides:
        return _set_adsorbate_build_info(
            binding_overrides[adsorbate],
            builder="manual",
            adsorbate_input=adsorbate,
        )
    return None


def _build_ase_adsorbate(
    adsorbate: str,
    smiles: str | None = None,
    smiles_source: str | None = None,
    fallback_reason: str | None = None,
) -> Atoms | None:
    # Try ASE molecule database first
    ase_known = {
        "H2": "H2",
        "H2O": "H2O",
        "NH3": "NH3",
        "CO2": "CO2",
        "CH4": "CH4",
        "N2": "N2",
        "O2": "O2",
        "NO": "NO",
        "CH": "CH",
        "NH": "NH",
        "H2S": "SH2",  # g2 names hydrogen sulfide SH2 (S first, the binding atom)
    }
    if adsorbate in ase_known:
        try:
            mol = ase_molecule(ase_known[adsorbate])
            # Ensure binding atom (index 0) points toward the surface:
            # translate so it is at origin, flip z if other atoms are below it.
            return _set_adsorbate_build_info(
                _orient_binding_atom_down(mol),
                builder="ase",
                adsorbate_input=adsorbate,
                smiles=smiles,
                smiles_source=smiles_source,
                fallback_reason=fallback_reason,
            )
        except Exception:
            pass
    return None


def _build_manual_molecular_adsorbate(
    adsorbate: str,
    smiles: str | None = None,
    smiles_source: str | None = None,
    fallback_reason: str | None = None,
) -> Atoms | None:
    # Manual construction for radicals
    manual_geometries: dict[str, Atoms] = {
        # --- Original ---
        "OH": Atoms("OH", positions=[[0, 0, 0], [0, 0, 0.97]]),
        "OOH": Atoms("OOH", positions=[[0, 0, 0], [0, 0, 1.33], [0.95, 0, 1.85]]),
        "SH": Atoms("SH", positions=[[0, 0, 0], [0, 0, 1.34]]),
        "CH3": Atoms("CH3", positions=[
            [0.0, 0.0, 0.0],   # C (binding)
            [0.0, 1.03, 0.63],
            [0.89, -0.51, 0.63],
            [-0.89, -0.51, 0.63],
        ]),
        "CH2": Atoms("CH2", positions=[[0, 0, 0], [0.63, 0, 0.88], [-0.63, 0, 0.88]]),
        # --- NRR intermediates ---
        # NH2: amino radical, N binds, 2H up (sp3-like, ~107° H-N-H)
        "NH2": Atoms("NH2", positions=[
            [0.0, 0.0, 0.0],    # N (binding)
            [0.48, 0.0, 0.84],  # H
            [-0.48, 0.0, 0.84], # H
        ]),
        # NNH: diazenyl radical *N=N-H, terminal N binds, N=N 1.25 Å, N-H 1.02 Å
        "NNH": Atoms("NNH", positions=[
            [0.0, 0.0, 0.0],    # N (binding, terminal)
            [0.0, 0.0, 1.25],   # N
            [0.0, 0.87, 1.72],  # H
        ]),
        # NNH2: *N=NH2, terminal N binds, N=N 1.25 Å
        "NNH2": Atoms("NNH2", positions=[
            [0.0, 0.0, 0.0],     # N (binding, terminal)
            [0.0, 0.0, 1.25],    # N
            [0.48, 0.0, 1.85],   # H
            [-0.48, 0.0, 1.85],  # H
        ]),
        # NHNH: diazene HN=NH, one N binds (η¹), N=N 1.25 Å, N-H 1.02 Å
        "NHNH": Atoms("NHNH", positions=[
            [0.0, 0.0, 0.0],     # N (binding)
            [0.0, 0.0, 1.25],    # N
            [-0.87, 0.0, -0.47], # H on binding N (pointing down/away)
            [0.87, 0.0, 1.72],   # H on remote N
        ]),
        # NHNH2: *NH-NH2, N-N 1.45 Å (single bond)
        "NHNH2": Atoms("NHNH2", positions=[
            [0.0, 0.0, 0.0],     # N (binding, NH end)
            [0.0, 0.0, 1.45],    # N (NH2)
            [-0.87, 0.0, -0.47], # H on binding N
            [0.48, 0.0, 2.09],   # H on NH2
            [-0.48, 0.0, 2.09],  # H on NH2
        ]),
        # NH2NH2: hydrazine *NH2-NH2, N-N 1.45 Å
        "NH2NH2": Atoms("NH2NH2", positions=[
            [0.0, 0.0, 0.0],     # N (binding)
            [0.0, 0.0, 1.45],    # N
            [0.48, 0.83, -0.36], # H on binding N
            [-0.48, -0.83, -0.36], # H on binding N
            [0.48, 0.83, 1.81],  # H on remote N
            [-0.48, -0.83, 1.81],  # H on remote N
        ]),
        # --- NOXRR intermediates ---
        # NO2: nitrogen dioxide, N binds, N=O 1.20 Å, O-N-O ~134°
        "NO2": Atoms("NO2", positions=[
            [0.0, 0.0, 0.0],    # N (binding)
            [0.98, 0.0, 0.72],  # O
            [-0.98, 0.0, 0.72], # O
        ]),
        # NO3: nitrate, N binds, N-O ~1.26 Å, planar
        "NO3": Atoms("NO3", positions=[
            [0.0, 0.0, 0.0],     # N (binding)
            [0.0, 1.09, 0.63],   # O
            [0.95, -0.55, 0.63], # O
            [-0.95, -0.55, 0.63],# O
        ]),
        # NOH: *N-OH, N binds, N-O 1.40 Å, O-H 0.97 Å
        "NOH": Atoms("NOH", positions=[
            [0.0, 0.0, 0.0],    # N (binding)
            [0.0, 0.0, 1.40],   # O
            [0.0, 0.78, 1.87],  # H
        ]),
        # HNO: nitroxyl *NH=O, N binds, N=O 1.21 Å, N-H 1.06 Å
        "HNO": Atoms("HNO", positions=[
            [0.0, 0.0, 0.0],    # N (binding)
            [0.97, 0.0, 0.70],  # O
            [-0.53, 0.0, -0.87],# H (pointing down)
        ]),
        # NHOH: *NH-OH, N binds, N-O 1.40 Å
        "NHOH": Atoms("NHOH", positions=[
            [0.0, 0.0, 0.0],    # N (binding)
            [0.0, 0.0, 1.40],   # O
            [-0.87, 0.0, -0.47],# H on N
            [0.78, 0.0, 1.87],  # H on O
        ]),
        # ONO: O-bound nitrite *O-N=O, O binds
        "ONO": Atoms("ONO", positions=[
            [0.0, 0.0, 0.0],    # O (binding)
            [0.0, 0.0, 1.40],   # N
            [0.0, 0.98, 2.12],  # O
        ]),
        # --- CO2RR intermediates ---
        # COOH: carboxyl *C(=O)OH, C binds, C=O 1.21 Å, C-O 1.36 Å
        "COOH": Atoms("COOH", positions=[
            [0.0, 0.0, 0.0],     # C (binding)
            [-0.87, 0.0, 0.70],  # O (=O)
            [0.87, 0.0, 0.70],   # O (-OH)
            [1.50, 0.0, 1.30],   # H
        ]),
        # OCHO: formate *O-CH=O (O-bound), O binds
        "OCHO": Atoms("OCHO", positions=[
            [0.0, 0.0, 0.0],    # O (binding)
            [0.0, 0.0, 1.36],   # C
            [0.0, 0.94, 1.95],  # H on C
            [0.0, -0.87, 2.06], # O (=O)
        ]),
        # CHO: formyl *CH=O, C binds, C=O 1.21 Å, C-H 1.10 Å
        "CHO": Atoms("CHO", positions=[
            [0.0, 0.0, 0.0],    # C (binding)
            [0.87, 0.0, 0.70],  # O
            [-0.55, 0.0, -0.87],# H
        ]),
        # COH: *C-OH, C binds, C-O 1.36 Å
        "COH": Atoms("COH", positions=[
            [0.0, 0.0, 0.0],    # C (binding)
            [0.0, 0.0, 1.36],   # O
            [0.0, 0.78, 1.87],  # H
        ]),
        # CHOH: *CH-OH, C binds
        "CHOH": Atoms("CHOH", positions=[
            [0.0, 0.0, 0.0],    # C (binding)
            [-0.60, 0.0, -0.87],# H on C
            [0.68, 0.0, 1.16],  # O
            [1.30, 0.0, 1.76],  # H on O
        ]),
        # CH2OH: hydroxymethyl *CH2-OH, C binds
        "CH2OH": Atoms("CH2OH", positions=[
            [0.0, 0.0, 0.0],     # C (binding)
            [0.52, 0.89, -0.36], # H
            [0.52, -0.89, -0.36],# H
            [0.0, 0.0, 1.43],    # O
            [0.0, 0.78, 1.90],   # H on O
        ]),
        # OCH3: methoxy *O-CH3, O binds, O-C 1.43 Å
        "OCH3": Atoms("OCH3", positions=[
            [0.0, 0.0, 0.0],    # O (binding)
            [0.0, 0.0, 1.43],   # C
            [0.0, 1.03, 1.93],  # H
            [0.89, -0.51, 1.93],# H
            [-0.89, -0.51, 1.93],# H
        ]),
        # CH3O: methoxy alias (same geometry as OCH3)
        "CH3O": Atoms("OCH3", positions=[
            [0.0, 0.0, 0.0],    # O (binding)
            [0.0, 0.0, 1.43],   # C
            [0.0, 1.03, 1.93],  # H
            [0.89, -0.51, 1.93],# H
            [-0.89, -0.51, 1.93],# H
        ]),
        # --- C2 CO2RR intermediates ---
        # OCCO: *OC-CO* (C-bound, oxalate-like), C-C 1.54 Å, C=O 1.21 Å
        "OCCO": Atoms("OCCO", positions=[
            [0.0, 0.0, 0.0],    # C (binding)
            [0.0, 0.0, 1.54],   # C
            [-0.87, 0.0, -0.70],# O on C1
            [0.87, 0.0, 2.24],  # O on C2
        ]),
        # OCCOH: *OC-C(OH), C-bound
        "OCCOH": Atoms("OCCOH", positions=[
            [0.0, 0.0, 0.0],     # C (binding)
            [0.0, 0.0, 1.54],    # C
            [-0.87, 0.0, -0.70], # O on C1 (=O)
            [0.87, 0.0, 2.07],   # O on C2 (-OH)
            [1.50, 0.0, 2.67],   # H on OH
        ]),
        # COCHO: *CO-CHO (glyoxal-like), C-bound
        "COCHO": Atoms("COCHO", positions=[
            [0.0, 0.0, 0.0],     # C (binding)
            [0.0, 0.0, 1.54],    # C
            [-0.87, 0.0, -0.70], # O on C1 (=O)
            [0.87, 0.0, 2.24],   # O on C2 (=O)
            [-0.55, 0.0, 2.41],  # H on C2
        ]),
        # --- AOR intermediates ---
        # CH3CO: acetyl *C(=O)CH3, C binds
        "CH3CO": Atoms("CH3CO", positions=[
            [0.0, 0.0, 0.0],     # C (binding, carbonyl)
            [0.87, 0.0, 0.70],   # O (=O)
            [0.0, 0.0, -1.54],   # C (methyl)
            [0.0, 1.03, -2.04],  # H
            [0.89, -0.51, -2.04],# H
            [-0.89, -0.51, -2.04],# H
        ]),
    }
    if adsorbate in manual_geometries:
        return _set_adsorbate_build_info(
            manual_geometries[adsorbate],
            builder="manual",
            adsorbate_input=adsorbate,
            smiles=smiles,
            smiles_source=smiles_source,
            fallback_reason=fallback_reason,
        )
    return None


def _build_adsorbate_atoms(adsorbate: str) -> Atoms:
    """Build an ASE Atoms object for the adsorbate (binding atom at index 0).

    Thin wrapper that applies the configured per-molecule binding-atom contract
    on top of whichever builder produced the geometry: if the leading atom is
    not the configured binding element (adsorption.binding_atoms), the molecule
    is permuted and re-oriented so the chemically correct atom faces the
    surface. This is the single enforcement point for the index-0 convention.
    """
    expected = _expected_binding_element(adsorbate)
    mol = _build_adsorbate_atoms_impl(adsorbate, expected)
    return _ensure_binding_atom_first(mol, expected)


def build_adsorbate_atoms(adsorbate: str) -> Atoms:
    """Build a reusable adsorbate/gas-reference ASE molecule.

    This public wrapper exposes the same label/SMILES/name resolution used by
    surface placement without placing the molecule on a slab. It deliberately
    does not assign charge, spin, or calculation settings.
    """
    return _build_adsorbate_atoms(adsorbate)


def _build_adsorbate_atoms_impl(adsorbate: str, binding_element: str | None) -> Atoms:
    """Build an ASE Atoms object for the adsorbate molecule/atom.

    AutoAdsorbate is preferred for SMILES-backed molecules because it handles
    RDKit conformer generation and binding-atom surrogate markers. Hand-tuned
    geometries remain authoritative for single atoms and critical simple
    species such as C-down CO.
    """
    single_atom = _build_single_atom_adsorbate(adsorbate)
    if single_atom is not None:
        return single_atom

    binding_override = _build_binding_override_adsorbate(adsorbate)
    if binding_override is not None:
        return binding_override

    if adsorbate in RADICAL_ADSORBATES and not _has_known_smiles_label(adsorbate):
        # Known short radical labels such as CH/NH/OH already have local
        # geometries. Avoid sending them through OPSIN as if they were names.
        ase_atoms = _build_ase_adsorbate(adsorbate)
        if ase_atoms is not None:
            return ase_atoms

        manual_atoms = _build_manual_molecular_adsorbate(adsorbate)
        if manual_atoms is not None:
            return manual_atoms

    smiles_resolution = resolve_adsorbate_smiles(adsorbate)
    smiles = smiles_resolution.smiles
    smiles_source = smiles_resolution.source
    autoadsorbate_error: str | None = None
    if _should_try_autoadsorbate_first(adsorbate, smiles):
        atoms, autoadsorbate_error = _try_build_adsorbate_atoms_from_smiles(
            smiles or "",
            binding_element=binding_element,
            adsorbate_input=adsorbate,
            smiles_source=smiles_source,
        )
        if atoms is not None:
            return atoms

    ase_atoms = _build_ase_adsorbate(
        adsorbate,
        smiles=smiles,
        smiles_source=smiles_source,
        fallback_reason=autoadsorbate_error,
    )
    if ase_atoms is not None:
        return ase_atoms

    manual_atoms = _build_manual_molecular_adsorbate(
        adsorbate,
        smiles=smiles,
        smiles_source=smiles_source,
        fallback_reason=autoadsorbate_error,
    )
    if manual_atoms is not None:
        return manual_atoms

    if smiles:
        atoms, autoadsorbate_error = _try_build_adsorbate_atoms_from_smiles(
            smiles,
            adsorbate_input=adsorbate,
            smiles_source=smiles_source,
            binding_element=binding_element,
        )
        if atoms is not None:
            return atoms
        raise ValueError(
            f"Could not build adsorbate {adsorbate!r} from SMILES {smiles!r}: "
            f"{autoadsorbate_error}"
        )

    raise ValueError(
        f"Unknown adsorbate: {adsorbate!r}. "
        "Add it to _build_adsorbate_atoms(), config.ADSORBATE_SMILES, "
        "pass a SMILES string as 'smiles:<SMILES>', or install/configure "
        f"OPSIN name resolution. Last OPSIN error: {smiles_resolution.error!r}."
    )
