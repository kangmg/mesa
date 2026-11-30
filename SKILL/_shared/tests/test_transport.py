import importlib.util
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("mesa_io", Path(__file__).resolve().parents[1] / "mesa_io.py")
transport = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transport)


class TransportTest(unittest.TestCase):
    def test_payload_and_response_are_preserved(self):
        payload = {"model": "fixture", "input": [{"role": "user", "content": "test"}]}
        response = {"output": [], "usage": {"input_tokens": 3}}
        with patch.object(transport.urllib.request, "urlopen", return_value=io.BytesIO(json.dumps(response).encode())) as send:
            self.assertEqual(transport.call_openai(payload, "fake-key"), response)
        request = send.call_args.args[0]
        self.assertEqual(json.loads(request.data), payload)
        self.assertEqual(request.get_header("Authorization"), "Bearer fake-key")
        self.assertEqual(send.call_args.kwargs["timeout"], 600)

    def test_http_and_network_failures_are_not_success(self):
        failures = [transport.urllib.error.HTTPError("https://example.test", 429, "limited", {}, io.BytesIO(b"limited")),
                    transport.urllib.error.URLError("offline")]
        for error in failures:
            with self.subTest(error=type(error).__name__), patch.object(transport.urllib.request, "urlopen", side_effect=error):
                with self.assertRaises(SystemExit):
                    transport.call_openai({}, "fake-key")
