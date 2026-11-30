"""Default constants and rule tables for the skill-backed slabuilder engine."""

from __future__ import annotations

# Slab generation defaults.
DEFAULT_VACUUM_ANGSTROM: float = 15.0
TARGET_LATERAL_SIZE_ANGSTROM: float = 7.5
LATERAL_TOLERANCE_ANGSTROM: float = 2.0
TARGET_SLAB_THICKNESS_ANGSTROM: float = 8.0
TARGET_ATOM_COUNT: int = 70
ATOM_COUNT_TOLERANCE: int = 40

BACKEND_OXIDE_NITRIDE: str = "surfaxe"
BACKEND_DEFAULT: str = "catkit"
BACKEND_SYMMETRY: str = "pymatgen"

# Adsorbate classification and chemistry defaults.
RADICAL_ADSORBATES: frozenset[str] = frozenset(
    ["O", "N", "C", "S", "H", "OH", "OOH", "SH", "NO", "CH", "NH", "CH2", "CH3",
     # --- NRR intermediates ---
     "NH2",           # amino radical
     "NNH",           # diazenyl (N2H), *N=NH
     "NNH2",          # *N=NH2
     "NHNH",          # diazene, HN=NH
     "NHNH2",         # *NH-NH2
     "NH2NH2",        # hydrazine on surface (*NH2-NH2)
     # --- NOXRR intermediates ---
     "NO2",           # nitrogen dioxide
     "NO3",           # nitrate
     "NOH",           # *N-OH (isomer of HNO)
     "HNO",           # nitroxyl *NH=O
     "NHOH",          # *NH-OH
     "ONO",           # *O-N=O (nitrite, O-bound)
     # --- CO2RR intermediates ---
     "COOH",          # carboxyl *C(=O)OH
     "OCHO",          # formate *O-CH=O (O-bound)
     "CHO",           # formyl *CH=O
     "COH",           # *C-OH (C-bound)
     "CHOH",          # *CH-OH
     "CH2OH",         # hydroxymethyl *CH2-OH
     "OCH3",          # methoxy *O-CH3
     "CH3O",          # methoxy alias
     # --- C2 CO2RR intermediates ---
     "OCCO",          # *OC-CO* (oxalate-like, C-bound)
     "OCCOH",         # *OC-COH
     "COCOH",         # *CO-COH
     "COCHO",         # *CO-CHO (glyoxal-like)
     # --- AOR intermediates ---
     "CH3CO",         # acetyl *C(=O)CH3
     ]
)

ADSORBATE_SMILES: dict[str, str] = {
    # --- original ---
    "H2O": "O",
    "NH3": "N",
    "CH4": "C",
    "CO2": "O=C=O",
    "N2": "N#N",
    "O2": "O=O",
    "NO": "N=O",
    "methanol": "CO",
    "MeOH": "CO",
    "MEOH": "CO",
    "CH3OH": "CO",
    "ethanol": "CCO",
    "EtOH": "CCO",
    "ETOH": "CCO",
    "C2H5OH": "CCO",
    # --- NRR intermediates ---
    "NNH": "[N]=[NH]",
    "NNH2": "[N]=[NH2]",
    "NHNH": "[NH]=[NH]",
    "NHNH2": "[NH][NH2]",
    "N2H4": "NN",
    # --- NOXRR intermediates ---
    "NO2": "[O][N]=O",
    "NO3": "[O][N](=O)=O",
    "NOH": "[N][OH]",
    "HNO": "[NH]=O",
    "NHOH": "[NH][OH]",
    "NH2OH": "N[OH]",
    "N2O": "[N-]=[N+]=O",
    "ONO": "[O][N]=O",
    "HNO3": "[O][N+](=O)[O-]",
    # --- CO2RR intermediates ---
    "COOH": "[C](=O)[OH]",
    "OCHO": "[O][CH]=O",
    "CHO": "[CH]=O",
    "COH": "[C][OH]",
    "HCOOH": "OC=O",
    "CH2O": "C=O",
    "H2CO": "C=O",
    "CHOH": "[CH][OH]",
    "CH2OH": "[CH2][OH]",
    "OCH3": "[O]C",
    "CH3O": "[O]C",
    # --- C2 CO2RR intermediates ---
    "OCCO": "O=[C][C]=O",
    "OCCOH": "O=[C][C]([OH])",
    "COCOH": "O=[C][C]([OH])",
    "COCHO": "O=[C][CH]=O",
    # --- ORR / OER ---
    "H2O2": "OO",
    "HOOH": "OO",
    # --- AOR intermediates ---
    "CH3CHO": "CC=O",
    "CH3CO": "C[C]=O",
    "CH3COOH": "CC(=O)O",
}

ADSORBATE_BINDING_ATOMS: dict[str, str] = {
    # --- original ---
    "CO": "C",
    "NO": "N",
    "CO2": "C",
    "N2": "N",
    "H2": "H",
    "O2": "O",
    "H2O": "O",
    "NH3": "N",
    "CH4": "C",
    "H2S": "S",
    "OH": "O",
    "OOH": "O",
    "SH": "S",
    "CH3": "C",
    "CH2": "C",
    "CH": "C",
    "NH": "N",
    "methanol": "O",
    "MeOH": "O",
    "MEOH": "O",
    "CH3OH": "O",
    "ethanol": "O",
    "EtOH": "O",
    "ETOH": "O",
    "C2H5OH": "O",
    # --- NRR ---
    "NH2": "N",
    "NNH": "N",       # terminal N binds
    "NNH2": "N",      # terminal N binds
    "NHNH": "N",      # one N binds (η¹)
    "NHNH2": "N",     # NH-end binds
    "NH2NH2": "N",    # one N binds
    "N2H4": "N",
    # --- NOXRR ---
    "NO2": "N",
    "NO3": "N",
    "NOH": "N",
    "HNO": "N",
    "NHOH": "N",
    "NH2OH": "N",
    "N2O": "N",
    "ONO": "O",       # O-bound nitrite
    "HNO3": "N",
    # --- CO2RR ---
    "COOH": "C",
    "OCHO": "O",      # formate O-bound
    "CHO": "C",
    "COH": "C",
    "HCOOH": "C",
    "CH2O": "C",
    "H2CO": "C",
    "CHOH": "C",
    "CH2OH": "C",
    "OCH3": "O",      # methoxy O-bound
    "CH3O": "O",
    # --- C2 CO2RR ---
    "OCCO": "C",
    "OCCOH": "C",
    "COCOH": "C",
    "COCHO": "C",
    # --- ORR ---
    "H2O2": "O",
    "HOOH": "O",
    # --- AOR ---
    "CH3CHO": "C",
    "CH3CO": "C",
    "CH3COOH": "C",
}

AUTOADSORBATE_FIRST_ADSORBATES: frozenset[str] = frozenset(ADSORBATE_SMILES.keys())
AUTOADSORBATE_ATTACK_ATOMS: tuple[str, ...] = ("O", "N", "S", "C")


