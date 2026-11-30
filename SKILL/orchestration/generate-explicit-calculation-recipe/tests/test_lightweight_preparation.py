import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import classify_procedure_information as classifier
import prepare_recipe
from generate_explicit_recipe import source_fingerprint


class PreparationTest(unittest.TestCase):
    def test_batch_preserves_local_source_identity_and_one_call(self):
        items = [{"folder": Path(f"P{i:03d}"), "source_text": f"Task {i}",
                  "sources": [{"source_id": "M001", "value": i, "source_json_pointer": f"/x/{i}"}]} for i in (1, 2)]
        response = {item["folder"].name: {"p_shared": [], "c_tasks": [{"task": item["source_text"], "source_ids": ["M001"]}]} for item in items}
        def request(prompt, model, validate):
            validate(response)
            return response
        with patch.object(classifier, "request_json", side_effect=request) as call:
            output = classifier.classify_batch(items, "test")
        self.assertEqual(call.call_count, 1)
        self.assertEqual([row[2][0]["task"] for row in output], ["Task 1", "Task 2"])
        self.assertEqual([row[0]["sources"][0]["value"] for row in output], [1, 2])

    def test_partial_or_cross_procedure_batch_rejected(self):
        items = [{"folder": Path(f"P{i:03d}"), "source_text": "Task", "sources": [{"source_id": "M001"}]} for i in (1, 2)]
        def request(prompt, model, validate):
            validate({"P001": {}})
        with patch.object(classifier, "request_json", side_effect=request), self.assertRaises(ValueError):
            classifier.classify_batch(items, "test")

    def test_changed_source_cannot_reuse_finalized_plan(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            strategy = {"strategy_id": "S1", "procedures": ["Relax"], "setting": 1}
            source = root / "strategy.json"
            source.write_text(json.dumps(dict(strategy, setting=2)))
            (root / "recipe_index.json").write_text(json.dumps({"source_fingerprint": source_fingerprint(strategy)}))
            with patch.object(prepare_recipe.subprocess, "run") as call, contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                prepare_recipe.main(["--strategy", str(source), "--out", str(root)])
            call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
