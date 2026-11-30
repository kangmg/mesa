"""Archived behavior checks for shared prose plumbing and bounded placement."""
import ast
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import types
import unittest
from unittest.mock import patch
from zipfile import ZipFile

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
    @unittest.skipUnless(ARCHIVE.exists(), "Requires recovery archive")
    def test_writer_prompts_context_and_paragraphs_match_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = Path(tmp) / "skeleton.docx"
            texts = ["Introduction", "{{INTRODUCTION_TEXT}}", "Results and Discussion",
                     "Fig. 1 | A caption.", "Methods", "UMA relaxation.", "References"]
            xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
            xml += ''.join('<w:p><w:pPr><w:pStyle w:val="1"/></w:pPr><w:r><w:t>'+t+'</w:t></w:r></w:p>' for t in texts)
            with ZipFile(doc, "w") as archive:
                archive.writestr("word/document.xml", xml+'</w:body></w:document>')
            for domain, folder, script in [('intro', 'write-introduction-section', 'write_introduction_section'),
                                           ('results', 'write-results-section', 'write_results_section')]:
                path = f"SKILL/manuscript/{domain}/{folder}/scripts/{script}.py"
                old, new = load(path, True), load(path)
                for source in (None, doc):
                    old_context, new_context = old.extract_docx_context(source), new.extract_docx_context(source)
                    self.assertEqual(old_context, new_context)
                    self.assertEqual(old.build_prompt({}, old_context), new.build_prompt({}, new_context))
                data = {"sections": [{"small_title": "Supported comparison", "text": "Energy 1.2345 eV.\n\nAnother paragraph."}]}
                self.assertEqual(old.normalize_sections(data), new.normalize_sections(data))
                bad = {"sections": [{"small_title": "Test", "content_blocks": [{"type": "equation", "text": "unsupported"}]}]}
                for module in (old, new):
                    with self.assertRaises(ValueError):
                        module.normalize_sections(bad)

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
            for label, cli, current in (("old", "new", load(MJS, True)), ("new", "new", module), ("legacy", "legacy", module)):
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
            self.assertEqual(results[1]["sites"], results[2]["sites"])
            self.assertGreater(results[0]["counts"]["total"], 0)
            self.assertIn("--input-sha256", commands[0])
            self.assertNotIn("--precursor-radius", commands[0])
            self.assertIn("--precursor-radius", commands[2])
            self.assertNotIn("--alpha-factor", commands[2])


if __name__ == "__main__":
    unittest.main()
