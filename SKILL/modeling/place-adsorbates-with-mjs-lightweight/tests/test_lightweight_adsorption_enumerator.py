from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "lightweight_adsorption_enumerator.py"


def load_module():
    spec = importlib.util.spec_from_file_location("lightweight_adsorption_enumerator", MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_linux_mode_is_deterministic_and_preserves_mixed_site_classes(tmp_path):
    pytest.importorskip("ase")
    from ase.build import fcc111
    from ase.io import write

    mod = load_module()
    slab = fcc111("Cu", size=(3, 3, 4), vacuum=10.0, orthogonal=False)
    slab.pbc = (True, True, False)
    top = mod.top_layer_indices(slab, 0.45)
    slab[top[0]].symbol = "Ni"
    slab_path = tmp_path / "CuNi111.vasp"
    write(slab_path, slab, format="vasp", direct=True, sort=False)

    def args(output):
        return SimpleNamespace(
            slab=[("CuNi", slab_path)],
            output=output,
            adsorbates="H,NO",
            top_layer_tolerance=0.45,
            neighbor_factor=1.12,
            environment_factor=1.55,
            gap=0.25,
            overlap_scale=0.65,
            max_candidates=100,
        )

    first = mod.run(args(tmp_path / "first"))
    second = mod.run(args(tmp_path / "second"))
    kinds = {site["site_kind"] for site in first["slabs"][0]["sites"]}
    ensembles = {site["ensemble"] for site in first["slabs"][0]["sites"]}

    assert kinds == {"top", "bridge", "threefold"}
    assert {"Ni", "Cu-Ni", "Cu-Cu-Ni"} <= ensembles
    assert first["method"] == "lightweight_periodic_surface_graph_v1"
    assert first["validation"]["selected_site_class_coverage"] == "pass"
    assert first["validation"]["determinism_sha256"] == second["validation"]["determinism_sha256"]
    assert all(Path(item["structure_path"]).is_file() for item in first["candidates"])
    assert any("does not reproduce weighted-alpha" in item for item in first["limitations"])


def test_non_linux_execution_fails_closed(tmp_path, monkeypatch):
    mod = load_module()
    monkeypatch.setattr(mod.sys, "platform", "win32")
    args = SimpleNamespace(output=tmp_path, slab=[], adsorbates="H")
    with pytest.raises(RuntimeError, match="Linux-only"):
        mod.run(args)


def test_default_cap_and_explicit_site_choices(tmp_path):
    from ase.build import fcc111
    from ase.io import write
    mod = load_module()
    slab_path = tmp_path / "slab.vasp"
    slab = fcc111("Cu", size=(3, 3, 4), vacuum=10)
    slab[mod.top_layer_indices(slab, 0.45)[0]].symbol = "Ni"
    write(slab_path, slab)
    assert len(mod.enumerate_sites(slab, 0.45, 1.12, 1.55)[0]) > 4
    args = SimpleNamespace(slab=[("Cu", slab_path)], output=tmp_path / "default",
        adsorbates="H,NO", top_layer_tolerance=0.45, neighbor_factor=1.12,
        environment_factor=1.55, gap=0.25, overlap_scale=0.65)
    result = mod.run(args)
    assert result["candidate_count"] == 8
    assert len(list((args.output / "candidates").glob("*.vasp"))) == 8
    for name in ("H", "NO"):
        assert sum(c["adsorbate"] == name for c in result["candidates"]) == 4
    snapshot = {p: p.read_bytes() for p in args.output.rglob("*") if p.is_file()}
    with pytest.raises(ValueError, match="output must be empty"):
        mod.run(args)
    assert snapshot == {p: p.read_bytes() for p in args.output.rglob("*") if p.is_file()}
    args.output = tmp_path / "selected"
    args.site = ["Cu:bridge:Cu-Cu"]
    result = mod.run(args)
    assert result["candidate_count"] == 2
    assert all(c["site_kind"] == "bridge" for c in result["candidates"])
    args.output = tmp_path / "invalid"
    args.site = ["Cu:bridge:Co-Re"]
    with pytest.raises(ValueError, match="unavailable site"):
        mod.run(args)
    assert not args.output.exists()
    args.site = []
    for adsorbates in ("", "H,H"):
        args.adsorbates = adsorbates
        with pytest.raises(ValueError, match="unique nonempty adsorbates"):
            mod.run(args)
        assert not args.output.exists()
