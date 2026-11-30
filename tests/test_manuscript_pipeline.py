import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
import tarfile
import types
from argparse import Namespace
from xml.etree import ElementTree as ET
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "SKILL/manuscript/polish/polish-manuscript-notation/scripts/polish_manuscript.py"
spec = importlib.util.spec_from_file_location("polish_pipeline", PATH)
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)
XML = b'''<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><w:body><w:p><w:r><w:t>{{TEXT}}</w:t></w:r></w:p><w:p><w:r><w:t>H2O</w:t></w:r></w:p><w:p><m:oMathPara><m:oMath><m:r><m:t>x=1</m:t></m:r></m:oMath></m:oMathPara></w:p></w:body></w:document>'''
CONFIG = {"stages": [
    {"operation": "placeholders", "config": {"policies": [{"placeholder": "{{TEXT}}", "action": "replace_with_text", "replacement_text": "Evidence-backed text."}]}},
    {"operation": "notation", "config": {"rules": [{"pattern": "H2O", "segments": [{"text": "H"}, {"text": "2", "subscript": True}, {"text": "O"}]}]}},
    {"operation": "equations", "config": {"mode": "auto"}},
]}


def fixture(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", XML)
        z.writestr("word/media/untouched.bin", b"unchanged figure bytes")


class PipelineTest(unittest.TestCase):
    def test_all_six_stages_match_archived_transformations(self):
        archive = ROOT / "project/mesa_refactor/pre_evidence_manuscript_B_20261010.tar.gz"
        if not archive.is_file():
            self.skipTest("Optional pre-B archive unavailable")
        stages = CONFIG["stages"] + [
            {"operation": "references", "config": {"references": {"1": "Correct source."}}},
            {"operation": "si_references", "config": {"si_citation_start_heading": "Supporting Information",
                "citation_map": {"[1]": "[S1]"}, "references": {"S1": "Supplementary source."}}},
            {"operation": "methods_to_si", "config": {}},
        ]
        extra = ''.join(f'<w:p><w:r><w:t>{s}</w:t></w:r></w:p>' for s in (
            'Geometry optimization detail.', 'Results', 'References', '[1] Old source.',
            'Supporting Information', 'Preserved details: Geometry optimization detail.', 'Supporting evidence [1].'))
        xml = XML.replace(b'</w:body>', extra.encode() + b'</w:body>')
        with tempfile.TemporaryDirectory() as tmp, tarfile.open(archive) as saved:
            root = Path(tmp)
            source = root / "source.docx"
            with zipfile.ZipFile(source, "w") as package:
                package.writestr("word/document.xml", xml)
                package.writestr("word/media/original.bin", b"unchanged")
            previous = source
            for i, stage in enumerate(stages):
                path = PATH.parents[2] / pipeline.ENGINES[stage["operation"]]
                old = types.ModuleType("legacy_stage_" + str(i))
                old.__file__ = str(path)
                sys.modules[old.__name__] = old
                exec(compile(saved.extractfile(str(path.relative_to(ROOT))).read(), str(path), 'exec'), old.__dict__)
                output, config, report = (root / f'{i}.{suffix}' for suffix in ('docx', 'json', 'report.json'))
                config.write_text(json.dumps(stage["config"]))
                if stage["operation"] == "methods_to_si":
                    result = old.move_details(previous, output, old.load_config(config))
                else:
                    result = old.run(Namespace(input_docx=str(previous), output_docx=str(output), config=str(config), report_json=str(report)))
                self.assertTrue(result["validation"]["ok"], result)
                previous = output
            final = root / "new.docx"
            with patch("subprocess.run", side_effect=AssertionError("No stage subprocesses")):
                pipeline.run(source, final, {"stages": stages})
            with zipfile.ZipFile(previous) as a, zipfile.ZipFile(final) as b:
                self.assertEqual(a.namelist(), b.namelist())
                for name in a.namelist():
                    if name == 'word/document.xml':
                        self.assertEqual(ET.canonicalize(a.read(name), rewrite_prefixes=True), ET.canonicalize(b.read(name), rewrite_prefixes=True))
                    else:
                        self.assertEqual(a.read(name), b.read(name))

    def test_one_output_equivalent_to_individual_engines(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.docx"
            fixture(source)
            old = root / "old"
            new = root / "new"
            old.mkdir()
            new.mkdir()
            config_dir = root / "configs"
            config_dir.mkdir()
            current = source
            engines = PATH.parents[2]
            for i, stage in enumerate(CONFIG["stages"]):
                config = config_dir / f"{i}.json"
                config.write_text(json.dumps(stage["config"]))
                output = old / f"{i}.docx"
                subprocess.run([sys.executable, str(engines / pipeline.ENGINES[stage["operation"]]),
                    "--input-docx", str(current), "--output-docx", str(output), "--config", str(config)], check=True, capture_output=True)
                current = output
            final = new / "final.docx"
            pipeline.run(source, final, CONFIG)
            self.assertEqual(len(list(new.iterdir())), 1)
            self.assertEqual(len(list(old.iterdir())), 3)
            with zipfile.ZipFile(current) as a, zipfile.ZipFile(final) as b:
                self.assertEqual(a.namelist(), b.namelist())
                for name in a.namelist():
                    self.assertEqual(a.read(name), b.read(name))

    def test_failure_does_not_publish_or_change_existing_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, output = root / "source.docx", root / "final.docx"
            fixture(source)
            output.write_bytes(b"previous approved output")
            with self.assertRaises(ValueError):
                pipeline.run(source, output, {"stages": [{"operation": "placeholders", "config": {"policies": []}}]})
            self.assertEqual(output.read_bytes(), b"previous approved output")
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["final.docx", "source.docx"])


if __name__ == "__main__":
    unittest.main()
