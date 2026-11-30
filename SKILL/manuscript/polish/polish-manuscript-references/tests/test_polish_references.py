from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_DIR / "scripts" / "polish_references.py"
W_URI = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def document_xml(
    first_label: str = "[1] Old first reference",
    second_label: str = "[2] Old second reference",
    include_stop: bool = True,
) -> bytes:
    stop = (
        "<w:p><w:r><w:t>Supporting</w:t></w:r>"
        '<w:r><w:t xml:space="preserve"> Information</w:t></w:r></w:p>'
        "<w:p><w:r><w:t>[1] SI reference must remain unchanged</w:t></w:r></w:p>"
        if include_stop
        else ""
    )
    xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{W_URI}"
 xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
 <w:body>
  <w:p><w:r><w:t>Methods</w:t></w:r></w:p>
  <w:p><m:oMathPara><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath></m:oMathPara></w:p>
  <w:p><w:r><w:drawing/></w:r></w:p>
  <w:p><w:r><w:t>Refer</w:t></w:r><w:r><w:t>ences</w:t></w:r></w:p>
  <w:p w:rsidR="001"><w:pPr><w:pStyle w:val="Reference"/></w:pPr>
   <w:r><w:rPr><w:i/></w:rPr><w:t>{first_label}</w:t></w:r>
  </w:p>
  <w:p><w:r><w:t>{second_label}</w:t></w:r></w:p>
  {stop}
  <w:sectPr/>
 </w:body>
</w:document>"""
    return xml.encode("utf-8")


def make_docx(path: Path, xml: bytes) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("_rels/.rels", "<Relationships/>")
        archive.writestr("word/document.xml", xml)
        archive.writestr("word/media/image1.png", b"unchanged-image")


def write_config(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")


def run_skill(
    input_docx: Path,
    output_docx: Path,
    config: Path,
    report: Path,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--input-docx",
            str(input_docx),
            "--output-docx",
            str(output_docx),
            "--config",
            str(config),
            "--report-json",
            str(report),
        ],
        text=True,
        capture_output=True,
        check=False,
    )


def read_document(path: Path) -> bytes:
    with zipfile.ZipFile(path, "r") as archive:
        return archive.read("word/document.xml")


class PolishReferencesTests(unittest.TestCase):
    def test_preserves_omml_drawings_package_parts_and_si_scope(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.docx"
            output = root / "output.docx"
            config = root / "config.json"
            report = root / "report.json"
            make_docx(source, document_xml())
            write_config(
                config,
                {
                    "reference_style": "numeric",
                    "references": {
                        "1": "Alpha & Beta. General Catalyst Study.",
                        "2": "Gamma <Delta>. Surface Chemistry.",
                    },
                    "main_references_heading": "References",
                    "stop_at_heading": "Supporting Information",
                },
            )

            result = run_skill(source, output, config, report)
            self.assertEqual(result.returncode, 0, result.stderr)
            xml = read_document(output)
            text = xml.decode("utf-8")
            ET.fromstring(xml)

            self.assertIn("[1] Alpha &amp; Beta. General Catalyst Study.", text)
            self.assertIn("[2] Gamma &lt;Delta&gt;. Surface Chemistry.", text)
            self.assertIn("[1] SI reference must remain unchanged", text)
            self.assertEqual(text.count("<m:oMath>"), 1)
            self.assertEqual(text.count("<w:drawing"), 1)
            self.assertIn('<w:pStyle w:val="Reference"/>', text)
            with zipfile.ZipFile(output, "r") as archive:
                self.assertEqual(archive.read("word/media/image1.png"), b"unchanged-image")
                self.assertIsNone(archive.testzip())

            payload = json.loads(report.read_text(encoding="utf-8"))
            self.assertTrue(payload["validation"]["ok"])
            self.assertEqual(payload["normalized_reference_numbers"], ["1", "2"])
            self.assertEqual(
                payload["preservation"]["omml_equation_elements_before"],
                payload["preservation"]["omml_equation_elements_after"],
            )
            self.assertTrue(payload["preservation"]["untouched_paragraphs_unchanged"])
            self.assertTrue(
                payload["preservation"]["target_paragraph_structure_unchanged"]
            )
            self.assertTrue(payload["preservation"]["non_document_parts_unchanged"])

    def test_supports_configurable_label_pattern_and_template(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.docx"
            output = root / "output.docx"
            config = root / "config.json"
            report = root / "report.json"
            make_docx(
                source,
                document_xml(
                    first_label="1. Old first reference",
                    second_label="2. Old second reference",
                    include_stop=False,
                ),
            )
            write_config(
                config,
                {
                    "references": {"1": "First.", "2": "Second."},
                    "stop_at_heading": None,
                    "reference_label_pattern": r"^(?P<number>\d+)\.\s*",
                    "replacement_template": "{number}. {reference}",
                },
            )

            result = run_skill(source, output, config, report)
            self.assertEqual(result.returncode, 0, result.stderr)
            text = read_document(output).decode("utf-8")
            self.assertIn("1. First.", text)
            self.assertIn("2. Second.", text)

    def test_fails_closed_for_unconfigured_reference(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.docx"
            output = root / "output.docx"
            config = root / "config.json"
            report = root / "report.json"
            make_docx(source, document_xml())
            output.write_bytes(b"preexisting-output")
            write_config(
                config,
                {
                    "references": {"1": "Only first."},
                    "main_references_heading": "References",
                    "stop_at_heading": "Supporting Information",
                },
            )

            result = run_skill(source, output, config, report)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(output.read_bytes(), b"preexisting-output")
            payload = json.loads(report.read_text(encoding="utf-8"))
            self.assertFalse(payload["validation"]["ok"])
            self.assertFalse(payload["output_written"])
            self.assertIn("2", payload["diagnostics"]["unconfigured_reference_numbers"])

    def test_selects_configured_heading_occurrence(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.docx"
            output = root / "output.docx"
            config = root / "config.json"
            report = root / "report.json"
            xml = document_xml().replace(
                b"<w:body>",
                b"<w:body><w:p><w:r><w:t>References</w:t></w:r></w:p>",
                1,
            )
            make_docx(source, xml)
            write_config(
                config,
                {
                    "references": {"1": "First.", "2": "Second."},
                    "main_references_heading": "References",
                    "main_references_heading_occurrence": 2,
                    "stop_at_heading": "Supporting Information",
                },
            )

            result = run_skill(source, output, config, report)
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(payload["scope"]["start_heading_occurrence"], 2)
            self.assertTrue(payload["validation"]["ok"])

    def test_fails_closed_when_stop_heading_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.docx"
            output = root / "output.docx"
            config = root / "config.json"
            report = root / "report.json"
            make_docx(source, document_xml(include_stop=False))
            write_config(
                config,
                {
                    "references": {"1": "First.", "2": "Second."},
                    "main_references_heading": "References",
                    "stop_at_heading": "Supporting Information",
                },
            )

            result = run_skill(source, output, config, report)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(output.exists())
            payload = json.loads(report.read_text(encoding="utf-8"))
            self.assertFalse(payload["validation"]["ok"])
            self.assertIn("Stop heading occurrence", payload["validation"]["errors"][0])

    def test_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.docx"
            first = root / "first.docx"
            second = root / "second.docx"
            config = root / "config.json"
            make_docx(source, document_xml())
            write_config(
                config,
                {
                    "references": {"1": "First.", "2": "Second."},
                    "main_references_heading": "References",
                    "stop_at_heading": "Supporting Information",
                },
            )

            first_result = run_skill(
                source,
                first,
                config,
                root / "first-report.json",
            )
            second_result = run_skill(
                first,
                second,
                config,
                root / "second-report.json",
            )
            self.assertEqual(first_result.returncode, 0, first_result.stderr)
            self.assertEqual(second_result.returncode, 0, second_result.stderr)
            self.assertEqual(read_document(first), read_document(second))


if __name__ == "__main__":
    unittest.main()
