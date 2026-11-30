"""Behavior checks for bounded weighted-alpha placement."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "project/mesa_refactor/pre_endpoint_manuscript_modeling_20261010.tar.gz"
MJS = "SKILL/modeling/place-adsorbates-with-mjs/scripts/place_adsorbates_with_mjs.py"


def load(path, archived=False):
    name = Path(path).stem + ("_archived" if archived else "_current")
    module = types.ModuleType(name)
    module.__file__ = str(ROOT / path)
    sys.modules[name] = module
    if archived:
        with tarfile.open(ARCHIVE) as archive:
            source = archive.extractfile(path).read().decode()
    else:
        source = (ROOT / path).read_text()
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    return module


class SharedRegression(unittest.TestCase):
    def test_mjs_geometry_regressions(self):
        path = "SKILL/modeling/place-adsorbates-with-mjs/tests/test_place_adsorbates_with_mjs.py"
        suite = load(path)
        import inspect
        for name, fn in vars(suite).items():
            if name.startswith("test_") and not inspect.signature(fn).parameters:
                with self.subTest(test=name):
                    fn()

    def test_mjs_cli_versions_share_runner_without_extra_exports(self):
        module = load(MJS)
        graph = {"metadata": {"cell": [[10, 0, 0], [0, 10, 0], [0, 0, 20]]}, "nodes": [
            {"id": "atom", "type": "P0", "classification": "atom", "position": [0, 0, 0], "element": "Pt", "atom_radius": 1},
            {"id": "site", "type": "P1", "classification": "regular", "position": [0, 0, 0],
             "surface_normal": [0, 0, 1], "placement": {"position": [0, 0, 4], "status": "test-only"}}]}
        commands = []
        def engine(command, run_dir, timeout):
            commands.append(command)
            path = run_dir / "weighted_alpha_graph.json"
            path.write_text(json.dumps(graph))
            return {"returncode": 0, "graph_exists": True, "graph_json": str(path)}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, exe, radius = [root / name for name in ("POSCAR", "engine.exe", "UFF.rad")]
            for p in (source, exe, radius):
                p.write_text("test-only staged input")
            results = []
            modes = [("new", "new", module), ("legacy", "legacy", module)]
            if ARCHIVE.is_file():
                modes.append(("old", "new", load(MJS, True)))
            for label, cli, current in modes:
                out = root / label
                with patch.object(current.sys, "platform", "win32"), patch.object(current, "run_engine_command", engine), contextlib.redirect_stdout(io.StringIO()):
                    current.main(["-f", str(source), "-a", "1", "--pbc", "110", "--exe", str(exe),
                                 "--radius-file", str(radius), "--allow-unpinned-runtime", "--engine-cli", cli, "--out-dir", str(out)])
                files = sorted(str(p.relative_to(out)) for p in out.rglob('*') if p.is_file())
                if label == "old":
                    self.assertEqual(len(files), 5)
                else:
                    self.assertEqual(files, ["prepared_input/POSCAR.POSCAR", "regular_adsorption_sites.json"])
                results.append(json.loads((out / "regular_adsorption_sites.json").read_text()))
            self.assertEqual(results[0]["sites"], results[1]["sites"])
            if len(results) == 3:
                self.assertEqual(results[0]["sites"], results[2]["sites"])
            self.assertGreater(results[0]["counts"]["total"], 0)
            self.assertIn("--input-sha256", commands[0])
            self.assertNotIn("--precursor-radius", commands[0])
            self.assertIn("--precursor-radius", commands[1])
            self.assertNotIn("--alpha-factor", commands[1])


if __name__ == "__main__":
    unittest.main()
