import importlib.util
import io
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("mesa_llm", Path(__file__).resolve().parents[1] / "llm.py")
llm = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(llm)


class CacheTest(unittest.TestCase):
    def test_cache_usage_input_invalidation_and_offline_reuse(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, {"MESA_LLM_CACHE": temporary + "/cache.sqlite3", "OPENAI_API_KEY": "test"}):
            response = {"output_text": '{"answer": 1}', "usage": {"input_tokens": 7}}
            with patch.object(llm.urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(json.dumps(response).encode())) as call:
                self.assertEqual(llm.request_json({"x": 1}, "test"), {"answer": 1})
                os.environ.pop("OPENAI_API_KEY")
                self.assertEqual(llm.request_json({"x": 1}, "test"), {"answer": 1})
                self.assertEqual(call.call_count, 1)
                with self.assertRaises(RuntimeError):
                    llm.request_json({"x": 2}, "test")
            with sqlite3.connect(temporary + "/cache.sqlite3") as connection:
                self.assertEqual(json.loads(connection.execute("SELECT usage FROM responses").fetchone()[0]), response["usage"])

    def test_invalid_response_is_not_cached(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, {"MESA_LLM_CACHE": temporary + "/cache.sqlite3", "OPENAI_API_KEY": "test"}):
            def reject(value):
                raise ValueError("bad contract")
            with patch.object(llm.urllib.request, "urlopen", return_value=io.BytesIO(b'{"output_text":"{}"}')):
                with self.assertRaises(ValueError):
                    llm.request_json({}, "test", validate=reject)
            with sqlite3.connect(temporary + "/cache.sqlite3") as connection:
                self.assertEqual(connection.execute("SELECT count(*) FROM responses").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
