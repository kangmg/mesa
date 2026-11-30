import argparse
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_backend_policy import COLLECTOR, WRITER


class LightweightOutputsTest(unittest.TestCase):
    def test_introduction_collector_keeps_sources_without_duplicate_evidence(self):
        script = next(p for p in Path(COLLECTOR.__file__).resolve().parents if p.name == "manuscript") / "intro/collect-introduction-evidence/scripts/collect_introduction_evidence.py"
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            sources = project / "sources.json"
            sources.write_text('{"primary_papers": []}')
            out = project / "out"
            command = [sys.executable, str(script), "--project", str(project), "--citation-sources", str(sources), "--outdir", str(out)]
            subprocess.run(command, check=True, capture_output=True)
            self.assertEqual([p.name for p in out.iterdir()], ["introduction_writer_digest.json"])
            digest = json.loads((out / "introduction_writer_digest.json").read_text())
            self.assertEqual(digest["source_files"]["citation_sources"], str(sources))
            self.assertEqual(digest["validation"]["selected_evidence_count"], 0)
            subprocess.run(command + ["--debug"], check=True, capture_output=True)
            self.assertEqual(len(list(out.iterdir())), 2)
            self.assertEqual(digest, json.loads((out / "introduction_writer_digest.json").read_text()))

    def test_results_collector_minimal_outputs_and_provenance(self):
        # Locate relative to the manuscript domain, independently of checkout name.
        script = next(p for p in Path(COLLECTOR.__file__).resolve().parents if p.name == "manuscript") / "results/collect-results-evidence/scripts/collect_results_evidence.py"
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            recipe = project / "strategy_execution/S1_explicit_recipe"
            recipe.mkdir(parents=True)
            out = project / "out"
            command = [sys.executable, str(script), "--project", str(project), "--strategy-id", "S1", "--outdir", str(out)]
            subprocess.run(command, check=True, capture_output=True)
            self.assertEqual([p.name for p in out.iterdir()], ["results_writer_digest.json"])
            digest = json.loads((out / "results_writer_digest.json").read_text())
            self.assertTrue(digest["input_paths"]["descriptor_summary"].startswith(str(recipe)))
            self.assertIn("descriptor_summary", digest["missing_inputs"])
            subprocess.run(command + ["--debug"], check=True, capture_output=True)
            self.assertEqual(len(list(out.iterdir())), 2)
            self.assertEqual(digest, json.loads((out / "results_writer_digest.json").read_text()))

    def test_methods_handoff_uses_recipe_root_and_preserves_legacy(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            selection = project / "strategy_execution/strategy_selection"
            selection.mkdir(parents=True)
            (selection / "selected_strategy.json").write_text(json.dumps({"strategy_id": "S1", "experiment": {"computational": {"methods": ["UMA"], "procedures": []}}}))
            (project / "strategy_execution/S1_explicit_recipe").mkdir()
            out = project / "evidence"
            out.mkdir()
            legacy = out / "methods_raw_evidence.json"
            legacy.write_text('{"historical":true}')
            subprocess.run([sys.executable, COLLECTOR.__file__, "--project", str(project), "--outdir", str(out)], check=True, capture_output=True)
            self.assertEqual({p.name for p in out.iterdir()}, {"methods_raw_evidence.json", "methods_writer_digest.json"})
            self.assertEqual(legacy.read_text(), '{"historical":true}')
            digest = out / "methods_writer_digest.json"
            text = project / "text"
            args = argparse.Namespace(digest=str(digest), outdir=str(text), formalism_guide="", no_llm=True, debug=False, markdown=False)
            WRITER.run(args)
            self.assertEqual({p.name for p in text.iterdir()}, {"methods_section_text.json"})
            result = json.loads((text / "methods_section_text.json").read_text())
            self.assertEqual(result["backend_policy"]["mode"], "uma_mlip")

    def test_results_reads_her_bundle_and_keeps_acceptance_boundary(self):
        script = next(p for p in Path(COLLECTOR.__file__).resolve().parents if p.name == "manuscript") / "results/collect-results-evidence/scripts/collect_results_evidence.py"
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            data = project / "strategy_execution/S1_explicit_recipe/free_energy"
            data.mkdir(parents=True)
            bundle = data / "alkaline_her_bookkeeping.json"
            bundle.write_text(json.dumps({"descriptors": [
                {"motif": "valid", "evidence_acceptance_state": "accepted-with-caveat", "evidence_caveats": ["bounded"]},
                {"motif": "invalid", "evidence_acceptance_state": "failed"}],
                "activity_ranking": [{"motif": "invalid", "rank": 1}, {"motif": "valid", "rank": 2}],
                "state_table": []}))
            out = project / "out"
            subprocess.run([sys.executable, str(script), "--project", str(project), "--strategy-id", "S1", "--outdir", str(out)], check=True, capture_output=True)
            digest = json.loads((out / "results_writer_digest.json").read_text())
            self.assertEqual(digest["input_paths"]["descriptor_summary"], str(bundle))
            tables = digest["computed_tables"]
            self.assertEqual([r["motif"] for r in tables["activity_ranking"]], ["valid"])
            self.assertEqual(tables["descriptors"][0]["evidence_caveats"], ["bounded"])
            self.assertEqual(tables["descriptors"][1]["evidence_acceptance_state"], "failed")


if __name__ == "__main__":
    unittest.main()
