import importlib.util
import argparse
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
WRITER = ROOT / "SKILL/manuscript/akct/write-title-abstract-keywords-conclusion/scripts/write_abstract_keywords_conclusion.py"
INSERTER = ROOT / "SKILL/manuscript/general/insert-section-into-docx/scripts/insert_section_docx.py"
spec = importlib.util.spec_from_file_location("akc_writer", WRITER)
writer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(writer)


class BundleTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.template = self.root / "input.docx"
        paragraphs = ["{{TITLE}}", "{{ABSTRACT_TEXT}}", "{{KEYWORDS_TEXT}}", "{{CONCLUSION_TEXT}}"]
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        xml += ''.join(f'<w:p><w:r><w:t>{p}</w:t></w:r></w:p>' for p in paragraphs)
        xml += '</w:body></w:document>'
        with zipfile.ZipFile(self.template, "w") as z:
            z.writestr("word/document.xml", xml)
            z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
            z.writestr("word/media/figure.bin", b"preserved")
        akc = {"title": {"text": "Title"}, "abstract": {"text": "Abstract"},
               "keywords": ["one", "two"], "conclusion": {"paragraphs": ["First.", "Second."]}}
        self.bundle = writer.section_bundle("S1", self.template, akc)
        self.source = self.root / "sections.json"
        self.source.write_text(json.dumps({"section_bundle": self.bundle}))

    def insert(self, template, source, output, *extra):
        return subprocess.run([sys.executable, str(INSERTER), "--template", str(template),
            "--section-json", str(source), "--output", str(output), *extra], capture_output=True, text=True)

    def test_bundle_matches_four_insertions_without_reports(self):
        final = self.root / "new/final.docx"
        result = self.insert(self.template, self.source, final)
        self.assertEqual(result.returncode, 0, result.stderr)
        current = self.template
        for name, section in self.bundle.items():
            source = self.root / f"{name}.json"
            source.write_text(json.dumps(section))
            output = self.root / f"old/{name}.docx"
            result = self.insert(current, source, output, "--placeholder", section["target_placeholders"]["text"], "--title-placeholder", "")
            self.assertEqual(result.returncode, 0, result.stderr)
            current = output
        with zipfile.ZipFile(final) as new, zipfile.ZipFile(current) as old:
            self.assertEqual(set(new.namelist()), set(old.namelist()))
            for name in new.namelist():
                self.assertEqual(new.read(name), old.read(name))
        self.assertEqual(len(list(final.parent.iterdir())), 1)

    def test_missing_placeholder_preserves_previous_output(self):
        self.bundle["title"]["target_placeholders"]["text"] = "{{MISSING}}"
        self.source.write_text(json.dumps({"section_bundle": self.bundle}))
        output = self.root / "final.docx"
        output.write_bytes(b"previous")
        self.assertNotEqual(self.insert(self.template, self.source, output).returncode, 0)
        self.assertEqual(output.read_bytes(), b"previous")

    def test_writer_default_is_one_bundle(self):
        out = self.root / "writer"
        result = subprocess.run([sys.executable, str(WRITER), "--manuscript-docx", str(self.template),
            "--outdir", str(out), "--no-llm"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([p.name for p in out.iterdir()], ["title_abstract_keywords_conclusion_text.json"])
        payload = json.loads(next(out.iterdir()).read_text())
        self.assertEqual(set(payload["section_bundle"]), set(self.bundle))
        self.assertEqual(payload["section_json_paths"], {})

    def test_equations_still_require_conversion(self):
        self.bundle["abstract"]["sections"][0]["content_blocks"] = [{"type": "equation", "latex": "x=1"}]
        self.source.write_text(json.dumps({"section_bundle": self.bundle}))
        result = self.insert(self.template, self.source, self.root / "final.docx", "--pandoc", str(self.root / "absent-pandoc"))
        self.assertNotEqual(result.returncode, 0)

    def test_si_one_bundle_fills_five_targets(self):
        spec = importlib.util.spec_from_file_location("si_writer_test", ROOT / "SKILL/manuscript/si/write-supporting-information/scripts/write_supporting_information.py")
        si = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(si)
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        xml += ''.join(f'<w:p><w:r><w:t>{p}</w:t></w:r></w:p>' for p in si.TARGET_PLACEHOLDERS.values())
        xml += '<w:p><w:r><w:t>Geometry optimization</w:t></w:r></w:p>'
        xml += '<w:p><w:r><w:t>Relaxations used UMA.</w:t></w:r></w:p>'
        xml += '</w:body></w:document>'
        with zipfile.ZipFile(self.template, "w") as z:
            z.writestr("word/document.xml", xml)
            z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        out = self.root / "si"
        payload = si.run(argparse.Namespace(manuscript_docx=str(self.template), strategy_id="S1", outdir=str(out)))
        self.assertEqual(len(payload["section_bundle"]), 5)
        self.assertEqual(len(list(out.iterdir())), 1)
        final = self.root / "si.docx"
        result = self.insert(self.template, out / "supporting_information_text.json", final)
        self.assertEqual(result.returncode, 0, result.stderr)
        with zipfile.ZipFile(final) as z:
            text = z.read("word/document.xml").decode()
            self.assertNotIn("{{", text)
            self.assertIn("Supplementary figures", text)

    def test_si_missing_calculation_details_remain_explicit(self):
        spec = importlib.util.spec_from_file_location("si_missing_test", ROOT / "SKILL/manuscript/si/write-supporting-information/scripts/write_supporting_information.py")
        si = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(si)
        payload = si.run(argparse.Namespace(manuscript_docx=str(self.template), strategy_id="S1", outdir=str(self.root / "si")))
        self.assertEqual(payload["missing_details"], ["dft_calculation_details"])
        self.assertNotIn("dft_calculation_details", payload["section_bundle"])
