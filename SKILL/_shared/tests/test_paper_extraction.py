import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paper_extraction as engine


class ExtractionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pdf = self.root / "paper.pdf"
        self.pdf.write_bytes(b"%PDF-1.4\nfixture\n%%EOF")
        self.output = self.root / "nested/paper_response.json"
        self.args = [str(self.pdf), "--save-response", str(self.output)]

    def response(self, role="strategy"):
        name, keys = engine.ASSIGNMENTS[role]
        return {"output_text": name + " = " + repr(dict.fromkeys(sorted(keys))), "usage": {"input_tokens": 12}}

    def run_engine(self, role="strategy", extra=()):
        with contextlib.redirect_stdout(io.StringIO()):
            return engine.run(role, "fixture prompt", argv=self.args + list(extra))

    def test_single_file_reuse_without_key_and_input_invalidation(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fake"}), patch.object(engine, "call_openai", return_value=self.response()) as send:
            self.run_engine()
            os.environ.pop("OPENAI_API_KEY")
            self.run_engine()
            self.assertEqual(send.call_count, 1)
            original = self.output.read_bytes()
            for extra in (["--model", "different"], ["--task-note", "different"]):
                with self.assertRaises(SystemExit):
                    self.run_engine(extra=extra)
            self.pdf.write_bytes(b"%PDF-1.4\nchanged\n%%EOF")
            with self.assertRaises(SystemExit):
                self.run_engine()
            self.assertEqual(self.output.read_bytes(), original)
            self.assertEqual(len(list(self.output.parent.iterdir())), 1)

    def test_invalid_response_is_not_published(self):
        for response in ({"output_text": "paper_decomposition = {}"},
                         dict(self.response(), status="incomplete"), {"output_text": ""}):
            with patch.dict(os.environ, {"OPENAI_API_KEY": "fake"}), patch.object(engine, "call_openai", return_value=response):
                with self.assertRaises(SystemExit):
                    self.run_engine()
                self.assertFalse(self.output.exists())

    def test_no_python_execution(self):
        for text in ("paper_decomposition = __import__('os').getcwd()", "paper_decomposition = {}; print('x')"):
            with self.assertRaises(SystemExit):
                engine.validate_assignment(text, "strategy")

    def test_pdf_and_dry_run_never_call_api(self):
        with patch.object(engine, "call_openai") as send:
            self.run_engine(extra=["--dry-run"])
            self.assertFalse(self.output.exists())
            self.pdf.write_bytes(b"not a PDF")
            with self.assertRaises(SystemExit):
                self.run_engine()
            send.assert_not_called()

    def test_general_topic_and_timeout_preserved(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fake"}), patch.object(engine, "call_openai", return_value=self.response("general")) as send:
            self.run_engine("general", ["--topic", "catalysts", "--task-note", "bound scope"])
            content = send.call_args.args[0]["input"][0]["content"]
            self.assertEqual(content[1]["text"], "fixture prompt\n\nFocus topic: catalysts\n\nAdditional user context: bound scope")
            self.assertEqual(send.call_args.kwargs["timeout"], 180)

    def test_existing_legacy_file_preserved(self):
        self.output.parent.mkdir()
        self.output.write_text(json.dumps(self.response()))
        before = self.output.read_bytes()
        with patch.object(engine, "call_openai") as send, self.assertRaises(SystemExit):
            self.run_engine()
        send.assert_not_called()
        self.assertEqual(before, self.output.read_bytes())

    def test_experimental_claim_validator_retained(self):
        path = Path(__file__).resolve().parents[2] / "literature/extract-data-from-experiment/scripts/ask_pdf.py"
        spec = importlib.util.spec_from_file_location("experiment", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        text = "- author_reported_claim\n  - statement: reported claim\n  - source_locations:\n    - abstract: evidence\n    - conclusion: evidence"
        module.validate_author_reported_claim(text)
        with self.assertRaises(SystemExit):
            module.validate_author_reported_claim(text.replace("- conclusion: evidence", ""))
