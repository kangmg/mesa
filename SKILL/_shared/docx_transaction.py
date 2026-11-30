"""One package read and atomic publication for XML-only manuscript operations."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile
from xml.etree import ElementTree as ET
from word_xml import NS  # Stable Word prefixes in both standalone and composed stages.


def load_engine(path):
    name = "mesa_docx_" + Path(path).stem
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class Document:
    def __init__(self, source):
        self.source = Path(source).resolve()
        with zipfile.ZipFile(source) as package:
            if package.testzip():
                raise ValueError("Corrupt input DOCX")
            self.comment = package.comment
            self.parts = [(info, package.read(info.filename)) for info in package.infolist()]
        self.xml = next(data for info, data in self.parts if info.filename == "word/document.xml")
        ET.fromstring(self.xml)

    def apply(self, transform, config):
        xml, report = transform(self.xml, config)
        ET.fromstring(xml)
        if report.get("validation", {}).get("ok"):
            self.xml = xml
        return report

    def publish(self, output):
        output = Path(output).resolve()
        if output == self.source:
            raise ValueError("Preserve the input document; use a distinct output path")
        output.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix=".docx-", dir=output.parent)
        os.close(descriptor)
        try:
            with zipfile.ZipFile(temporary, "w") as package:
                package.comment = self.comment
                for info, data in self.parts:
                    package.writestr(info, self.xml if info.filename == "word/document.xml" else data)
            with zipfile.ZipFile(temporary) as package:
                if package.testzip() or package.namelist() != [i.filename for i, _ in self.parts]:
                    raise ValueError("DOCX package integrity failure")
                for info, data in self.parts:
                    if package.read(info.filename) != (self.xml if info.filename == "word/document.xml" else data):
                        raise ValueError(f"DOCX part changed: {info.filename}")
            os.replace(temporary, output)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return {"zip_integrity_ok": True, "bad_zip_member": None,
                "package_member_names_unchanged": True, "non_document_parts_unchanged": True,
                "output_promoted": True}


def parse_args():
    parser = argparse.ArgumentParser(description="Apply one configured DOCX transformation.")
    parser.add_argument("--input-docx", required=True)
    parser.add_argument("--output-docx", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--report-json", default="")
    return parser.parse_args()


def run_stage(args, transform):
    source, output = Path(args.input_docx), Path(args.output_docx)
    if args.report_json and Path(args.report_json).resolve() in (source.resolve(), output.resolve()):
        raise ValueError("Report must not overwrite a document")
    config = json.loads(Path(args.config).read_text())
    if source.resolve() == output.resolve():
        report = {"validation": {"ok": False, "errors": ["Input and output DOCX paths must differ."]}}
    else:
        document = Document(source)
        report = document.apply(transform, config)
        if report["validation"]["ok"]:
            report.setdefault("preservation", {}).update(document.publish(output))
            report["output_written"] = True
    report.update(input_docx=str(source), output_docx=str(output), config=str(args.config))
    if args.report_json:
        Path(args.report_json).write_text(json.dumps(report, indent=2) + "\n")
    return report
