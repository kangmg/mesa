"""Bulk, clean-slab and gas-reference construction for the active MESA skills.

Surface placement uses the dedicated geometric, MJS or AdsorbDiff entry points;
the old library placement and transform-proposal APIs are retired.
"""
from importlib import import_module

from slabuilder.compat import apply_numpy_compat

apply_numpy_compat()

_EXPORTS = {
    "fetch_bulk_structures": "fetch_bulk", "BulkEntry": "fetch_bulk",
    "SlabResult": "slab_gen", "generate_slab": "slab_gen",
    "build_adsorbate_atoms": "adsorption",
}
__all__ = list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(name)
    value = getattr(import_module("slabuilder." + _EXPORTS[name]), name)
    globals()[name] = value
    return value
