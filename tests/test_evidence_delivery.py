"""Evidence -> figure bundle -> document and exact-source literature reuse."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import tarfile
import types
from types import SimpleNamespace
import unittest
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "SKILL/_shared"))
from docx_transaction import load_engine


class EvidenceDeliveryTests(unittest.TestCase):
    def test_search_json_and_exact_source_reuse(self):
        engine = load_engine(ROOT / "SKILL/manuscript/general/extract-citation-sources/scripts/extract_citation_sources.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "paper.pdf"
            pdf.write_bytes(b"first source version")
            search = root / "search.json"
            search.write_text(json.dumps({"sections": {"domain_foundation": [
                {"title": "Paper", "doi": "10.123/test", "authors": ["A. Author"], "year": 2025}]}}))
            records = engine.parse_search_report(search)
            self.assertEqual(engine.parse_authors(records[0]["authors"]), ["A. Author"])
            with patch.object(engine, "extract_text_with_pdftotext", return_value=("Paper\nAbstract\nMeasured evidence.\nReferences\n", [])):
                library = engine.build_sources(root, [root], search)
                self.assertEqual(library["primary_papers"][0]["authors"], ["A. Author"])
                self.assertEqual(library["primary_papers"][0]["year"], "2025")
            destination = root / "citation_sources.json"
            payload = {"schema_version": 3, "primary_papers": [], "second_neighbor_references": [],
                       "canonical_method_references": [], "warnings": []}
            with patch.object(engine, "build_sources", return_value=payload) as build:
                first = engine.reusable_sources(root, [root], search, None, destination)
                destination.write_text(json.dumps(first))
                self.assertEqual(engine.reusable_sources(root, [root], search, None, destination), first)
                self.assertEqual(build.call_count, 1)
                pdf.write_bytes(b"changed source version")
                engine.reusable_sources(root, [root], search, None, destination)
                self.assertEqual(build.call_count, 2)
                engine.reusable_sources(root, [root], search, None, destination, refresh=True)
                self.assertEqual(build.call_count, 3)

    def test_figure_intent_reuse_still_remaps_current_evidence(self):
        mapper = load_engine(ROOT / "SKILL/manuscript/figure/map-strategy-figures/scripts/map_strategy_figures.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "recipe_index.json").write_text(json.dumps({"strategy_id": "S1", "procedures": []}))
            strategy = root / "strategy.json"
            strategy.write_text(json.dumps({"strategy_id": "S1", "models": [], "procedures": []}))
            args = mapper.parser().parse_args(["--recipe-root", str(root), "--strategy", str(strategy), "--figure-root", str(root)])
            response = {"output_text": json.dumps({"figures": [{"figure_type": "Free-energy diagram", "level": "useful"}]})}
            with patch.object(mapper, "load_env"), patch.dict("os.environ", {"OPENAI_API_KEY": "test-only"}), \
                 patch.object(mapper, "request_intents", return_value=response) as api, \
                 patch.object(mapper, "build_mapping", wraps=mapper.build_mapping) as mapping:
                first = mapper.map_figures(args)
                (root / "figure_bundle.json").write_text(json.dumps({"kind": "mesa_figure_bundle", "mapping": first}))
                self.assertEqual(mapper.map_figures(args), first)
                self.assertEqual(api.call_count, 1)
                self.assertEqual(mapping.call_count, 2)
                args.model = "different-model"
                mapper.map_figures(args)
                self.assertEqual(api.call_count, 2)

    def test_bundle_reuses_exports_and_matches_standalone_caption_records(self):
        figure = ROOT / "SKILL/manuscript/figure"
        pipeline = load_engine(figure / "realize-strategy-figures/scripts/prepare_figures.py")
        mapper = load_engine(figure / "map-strategy-figures/scripts/map_strategy_figures.py")
        realizer = load_engine(figure / "realize-strategy-figures/scripts/realize_strategy_figures.py")
        captioner = load_engine(figure / "caption-strategy-figures/scripts/caption_strategy_figures.py")
        inserter = load_engine(figure / "insert-strategy-figures-into-docx/scripts/insert_strategy_figures_docx.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            from PIL import Image
            image = root / "original.png"
            Image.new("RGB", (16, 16), "white").save(image)
            mapping = {"strategy_id": "S1", "figures": [{"id": "F1", "figure_type": "Free-energy diagram",
                "routed_type": "energy-diagram", "status": "mapped", "level": "useful", "artifacts": [str(image)]}]}
            options = SimpleNamespace(recipe_root=str(root), figure_root=str(root / "figures"),
                project_root=str(root), force=False, include_blocked=False, polish=False, model="unused")
            original_loader = pipeline.load_engine
            def loader(path):
                return mapper if Path(path).name == "map_strategy_figures.py" else original_loader(path)
            with patch.object(pipeline, "load_engine", side_effect=loader), patch.object(mapper, "map_figures", return_value=mapping):
                path = pipeline.prepare(options)
            bundle = json.loads(path.read_text())
            self.assertEqual(len([p for p in path.parent.rglob('*') if p.is_file()]), 1)
            record = bundle["realization"]["figures"][0]
            self.assertEqual(record["exported_files"], [str(image)])
            expected = captioner.build_caption_records(mapping, bundle["realization"])
            self.assertEqual(bundle["captions"]["captions"], expected)
            archive = ROOT / "project/mesa_refactor/pre_evidence_manuscript_B_20261010.tar.gz"
            if archive.is_file():
                legacy_root = root / "legacy"
                legacy_mapping = legacy_root / "mapping/figure_info.json"
                legacy_mapping.parent.mkdir(parents=True)
                legacy_mapping.write_text(json.dumps(mapping))
                with tarfile.open(archive) as saved:
                    for relative, argv in (
                        ("realize-strategy-figures/scripts/realize_strategy_figures.py", ["realize", "--mapping", str(legacy_mapping), "--project-root", str(root), "--figure-root", str(legacy_root)]),
                        ("caption-strategy-figures/scripts/caption_strategy_figures.py", ["caption", "--mapping", str(legacy_mapping), "--no-llm"])):
                        original_path = figure / relative
                        old = types.ModuleType("old_figure_" + original_path.stem)
                        old.__file__ = str(original_path)
                        exec(compile(saved.extractfile(str(original_path.relative_to(ROOT))).read(), str(original_path), 'exec'), old.__dict__)
                        with patch.object(sys, "argv", argv):
                            old.main()
                self.assertEqual(len([p for p in legacy_root.rglob('*') if p.is_file()]), 4)
                previous = json.loads((legacy_root / 'caption/caption_info.json').read_text())["captions"]
                for field in ('figure_title', 'caption', 'extended_caption', 'state'):
                    self.assertEqual(previous[0].get(field), expected[0].get(field))
                legacy_realization = json.loads((legacy_root / 'realization/figure_realization.json').read_text())
                self.assertEqual(Path(legacy_realization['figures'][0]['exported_files'][0]).read_bytes(), image.read_bytes())
            main, si, skipped, warnings = inserter.select_figures(bundle["captions"], bundle["realization"], {}, "Fig.", True)
            self.assertEqual(len(main), 1)
            self.assertFalse(skipped)
            collector = load_engine(ROOT / "SKILL/manuscript/results/collect-results-evidence/scripts/collect_results_evidence.py")
            # A current bundle must not load malformed superseded legacy mirrors.
            legacy = path.parent / "mapping/figure_info.json"
            legacy.parent.mkdir()
            legacy.write_text("not JSON")
            collection_args = SimpleNamespace(project=str(root), strategy="", strategy_id="S1",
                execution_root="", figure_root=str(path.parent), result_artifact="")
            with patch.object(collector, "load_json_if_exists", wraps=collector.load_json_if_exists) as reader:
                evidence = collector.collect_evidence(collection_args)
                self.assertEqual(sum(call.args[0] == path for call in reader.call_args_list), 1)
                self.assertEqual(len(evidence["figure_backbone"]), 1)
            template = root / "template.docx"
            with ZipFile(template, "w") as package:
                package.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>{{FIGURE_NUMBER}} | {{FIGURE_TITLE}} {{FIGURE_CAPTION}}</w:t></w:r></w:p></w:body></w:document>')
                package.writestr("word/_rels/document.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>')
                package.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
            output = root / "with_figures.docx"
            with patch.object(sys, "argv", ["insert", "--template", str(template), "--caption-info", str(path), "--output", str(output)]):
                self.assertEqual(inserter.main(), 0)
            with ZipFile(output) as package:
                document = ET.fromstring(package.read("word/document.xml"))
                self.assertEqual(len(document.findall('.//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}drawing')), 1)

    def test_multiple_original_exports_keep_distinct_paths(self):
        engine = load_engine(ROOT / "SKILL/manuscript/figure/realize-strategy-figures/scripts/realize_strategy_figures.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("one.png", "two.png"):
                (root / name).write_bytes(name.encode())
            exports = engine.copy_existing_exports({"artifacts": ["one.png", "two.png"]}, root, root / "out", "F1", False)
            self.assertEqual([p.name for p in exports], ["one.png", "two.png"])
            self.assertFalse((root / "out").exists())


if __name__ == "__main__":
    unittest.main()
