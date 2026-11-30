"""Historical read-only regressions for minimal manuscript artifacts."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tarfile
import types
from argparse import Namespace
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent / "mesa_cu"
FIG = Path("SKILL/manuscript/figure")
CITE = Path("SKILL/manuscript/general/insert-citations/scripts/insert_citations.py")


def load(relative):
    spec = importlib.util.spec_from_file_location(Path(relative).stem, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(root, relative, *args):
    result = subprocess.run([sys.executable, str(root / relative), *map(str, args)], capture_output=True, text=True)
    if result.returncode:
        raise AssertionError(result.stderr)
    return result


class ManuscriptRetention(unittest.TestCase):
    def test_writer_reuse_requires_matching_request_and_valid_output(self):
        helper = load("SKILL/_shared/section_writer.py")
        with tempfile.TemporaryDirectory() as tmp:
            digest = Path(tmp) / "digest.json"
            digest.write_text('{}')
            args = Namespace(digest=str(digest), outdir=tmp, formalism_guide="", no_llm=False,
                             model="model-one", debug=False, markdown=False, refresh=False)
            calls = []
            def transport(request, key):
                calls.append(request)
                return {"sections": [{"text": "valid"}]}
            engine = {
                "read_json": lambda p: json.loads(p.read_text()),
                "write_json": lambda p, data: p.write_text(json.dumps(data)),
                "load_formalism_guide": lambda p: "guide",
                "build_prompt": lambda d, c: json.dumps(d) + c,
                "build_payload": lambda m, p: {"model": m, "input": p},
                "load_default_env": lambda: None, "call_openai": transport,
                "parse_json_text": lambda x: x, "output_text": lambda x: x,
                "normalize_sections": lambda x: x["sections"],
                "assemble_output": lambda p, d, s, missing, source: {
                    "sections": s, "missing_details": missing, "validation": {"ok": all(x["text"] == "valid" for x in s)}},
            }
            with patch.dict("os.environ", {"OPENAI_API_KEY": "test-only"}):
                helper.run_sections(args, engine, "methods")
                helper.run_sections(args, engine, "methods")
                self.assertEqual(len(calls), 1)
                args.model = "model-two"
                helper.run_sections(args, engine, "methods")
                self.assertEqual(len(calls), 2)
                saved = Path(tmp) / "methods_section_text.json"
                corrupted = json.loads(saved.read_text())
                corrupted["sections"][0]["text"] = "invalid"
                saved.write_text(json.dumps(corrupted))
                helper.run_sections(args, engine, "methods")
                self.assertEqual(len(calls), 3)
                args.refresh = True
                helper.run_sections(args, engine, "methods")
                self.assertEqual(len(calls), 4)

    @unittest.skipUnless(BASE.is_dir(), "Requires previous checkout")
    def test_citation_selection_embeds_unchanged_audit(self):
        section = ROOT / "project/mg/strategy_execution/S4_methods/text/methods_section_text.json"
        sources = ROOT / "project/mg/references/citation_sources.json"
        if not section.exists() or not sources.exists():
            self.skipTest("Historical citation sources unavailable")
        script = Path("SKILL/manuscript/general/select-citations/scripts/select_citations.py")
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for label, root in (("old", BASE), ("new", ROOT)):
                run(root, script, "--section-json", section, "--citation-sources", sources,
                    "--outdir", work / label, "--no-llm")
            old = json.loads((work / "old/cited_section_text.json").read_text())
            new = json.loads((work / "new/cited_section_text.json").read_text())
            audit = json.loads((work / "old/citation_decisions.json").read_text())
            self.assertEqual(new.pop("citation_selection"), audit)
            self.assertEqual(new, old)
            self.assertEqual(len(list((work / "new").iterdir())), 1)

    def test_three_writer_engines_preserve_sections(self):
        archive = ROOT / "project/mesa_refactor/pre_manuscript_cleanup_20261010.tar.gz"
        if not archive.exists():
            self.skipTest("Pre-cleanup archive unavailable")
        for kind, group, skill, script in (
            ("introduction", "intro", "write-introduction-section", "write_introduction_section.py"),
            ("results", "results", "write-results-section", "write_results_section.py"),
            ("methods", "methods", "write-methods-sections", "write_methods_sections.py"),
        ):
            rel = Path("SKILL/manuscript") / group / skill / "scripts" / script
            digest = ROOT / f"project/mg/strategy_execution/S4_{kind}/evidence/{kind}_writer_digest.json"
            if not digest.exists():
                self.skipTest("Historical writer digest unavailable")
            current = load(rel)
            old = types.ModuleType("previous_writer")
            old.__file__ = str(ROOT / rel)
            with tarfile.open(archive) as tar:
                exec(compile(tar.extractfile(str(rel)).read(), old.__file__, "exec"), old.__dict__)
            with tempfile.TemporaryDirectory() as tmp:
                args = Namespace(digest=str(digest), outdir=tmp, manuscript_docx="", formalism_guide="",
                                 no_llm=True, model="unused", debug=False, markdown=False)
                before = old.run(args)
                after = current.run(args)
                before.pop("manuscript_context_path", None)
                after.pop("manuscript_context_path", None)
                self.assertEqual(before, after)
                self.assertEqual(len(list(Path(tmp).iterdir())), 1)
                args.no_llm = False
                response = {"output_text": json.dumps({"sections": after["sections"]})}
                with patch.dict("os.environ", {"OPENAI_API_KEY": "test-only"}), \
                        patch.object(current, "call_openai", return_value=response) as api, \
                        patch.object(current, "load_default_env"):
                    try:
                        current.run(args)
                    except SystemExit:
                        # Some historical deterministic prose intentionally fails
                        # public-text validation; its failure JSON must survive.
                        pass
                    api.assert_called_once()
                self.assertEqual(len(list(Path(tmp).iterdir())), 1)

    @unittest.skipUnless(BASE.is_dir() and importlib.util.find_spec("PIL"), "Requires historical checkout and Pillow")
    def test_historical_figures_and_captions(self):
        source = ROOT / "project/mg/strategy_execution/S4_figure/mapping/figure_info.json"
        if not source.exists():
            self.skipTest("Historical mapping unavailable")
        original = source.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            mapping = work / "mapping.json"
            fixture = json.loads(original.decode().replace(str(BASE), str(ROOT)))
            # Explicitly reuse an existing export; unresolved historical intents
            # alone would not exercise the actual image-to-DOCX handoff.
            image = ROOT / "project/mg/strategy_execution/S4_figure/exported/F4_energy-diagram.png"
            next(f for f in fixture["figures"] if f["id"] == "F4")["artifacts"].append(str(image))
            mapping.write_text(json.dumps(fixture))
            outputs = []
            for label, root in (("old", BASE), ("new", ROOT)):
                target = work / label
                run(root, FIG / "realize-strategy-figures/scripts/realize_strategy_figures.py",
                    "--mapping", mapping, "--project-root", ROOT, "--figure-root", target)
                result = json.loads((target / "realization/figure_realization.json").read_text())
                outputs.append(result)
            for old, new in zip(outputs[0]["figures"], outputs[1]["figures"]):
                self.assertEqual((old["id"], old["state"]), (new["id"], new["state"]))
                self.assertEqual(len(old["exported_files"]), len(new["exported_files"]))
                for a, b in zip(old["exported_files"], new["exported_files"]):
                    self.assertEqual(Path(a).read_bytes(), Path(b).read_bytes())
                self.assertNotIn("qa_file", new)
                self.assertTrue(all(Path(p).is_file() for p in new["source_files"]))
            caption = load(FIG / "caption-strategy-figures/scripts/caption_strategy_figures.py")
            with patch.object(sys, "argv", ["caption", "--mapping", str(mapping), "--realization",
                    str(work / "new/realization/figure_realization.json"), "--outdir", str(work / "new/caption")]), \
                    patch.object(caption, "call_openai", side_effect=AssertionError("Unexpected LLM call")), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(caption.main(), 0)
            self.assertEqual(len(list((work / "new/caption").iterdir())), 1)
            run(BASE, FIG / "caption-strategy-figures/scripts/caption_strategy_figures.py",
                "--mapping", mapping, "--realization", work / "old/realization/figure_realization.json",
                "--outdir", work / "old/caption", "--no-llm")
            for label, root in (("old", BASE), ("new", ROOT)):
                run(root, FIG / "insert-strategy-figures-into-docx/scripts/insert_strategy_figures_docx.py",
                    "--template", ROOT / "RESOURCE/manuscript_skeleton_polished.docx",
                    "--caption-info", work / label / "caption/caption_info.json",
                    "--realization", work / label / "realization/figure_realization.json",
                    "--output", work / label / "final.docx")
            with zipfile.ZipFile(work / "old/final.docx") as old, zipfile.ZipFile(work / "new/final.docx") as new:
                self.assertEqual(old.read("word/document.xml"), new.read("word/document.xml"))
                media = [p for p in new.namelist() if p.startswith("word/media/")]
                self.assertTrue(media)
                for name in media:
                    self.assertEqual(old.read(name), new.read(name))
            counts = [sum(p.is_file() for p in (work / label).rglob("*")) for label in ("old", "new")]
            self.assertLess(counts[1], counts[0] * .3)
            print("Historical figure/caption/DOCX retention:", counts)
        self.assertEqual(source.read_bytes(), original)

    @unittest.skipUnless((ROOT / "DEPENDENCY/tools/pandoc/bin/pandoc").is_file() and BASE.is_dir(), "Requires Pandoc and baseline")
    def test_citation_docx_matches_baseline(self):
        source = ROOT / "project/mg/strategy_execution/S4_methods/citations/cited_section_text.json"
        if not source.exists():
            self.skipTest("Historical citation input unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for label, root in (("old", BASE), ("new", ROOT)):
                run(root, CITE, "--cited-section-json", source, "--outdir", work / label)
            with zipfile.ZipFile(work / "old/cited_section.docx") as old, zipfile.ZipFile(work / "new/cited_section.docx") as new:
                self.assertEqual(old.read("word/document.xml"), new.read("word/document.xml"))
            self.assertEqual([p.name for p in (work / "new").iterdir()], ["cited_section.docx"])

    def test_invalid_document_preserves_existing_output(self):
        mod = load(CITE)
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "final.docx"
            output.write_bytes(b"previous")
            with patch.object(mod, "render", return_value={"docx_validation": {"xml_parts_parseable": False}}):
                with self.assertRaises(ValueError):
                    mod.main(["--cited-section-json", str(Path(tmp) / "source.json"), "--output-docx", str(output)])
            self.assertEqual(output.read_bytes(), b"previous")
            self.assertEqual(list(Path(tmp).iterdir()), [output])
