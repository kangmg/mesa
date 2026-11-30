"""Cross-domain contracts, using local synthetic fixtures and no paid services."""
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "SKILL/_shared"))
from strategy_contract import load_plan, validate_plan, validate_revision


def module(relative, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def strategy_plan():
    return {"target_task": {"statement": "A bounded claim", "author_reported_claim": None},
            "strategies": [{"strategy_id": "S1", "decision_target": "thermodynamics",
                "experiment": {"computational": {"procedures": ["Relax matched endpoints"]}},
                "author_claim_support_if_successful": {"expected_strength": "weak",
                    "maximum_supported_conclusion": "thermodynamic trend only", "out_of_scope": ["kinetics"]}}],
            "prioritization": {"recommended_order": ["S1"]}}


class StrategyTests(unittest.TestCase):
    def test_revision_requires_scope_and_bounded_continuation(self):
        plan = strategy_plan()
        plan['updated_strategies'] = plan.pop('strategies')
        plan['updated_prioritization'] = plan.pop('prioritization')
        target = copy.deepcopy(plan['target_task'])
        with self.assertRaises(ValueError):
            validate_revision(plan, target)
        plan['revision_context'] = {'scope_changes': []}
        with self.assertRaises(ValueError):
            validate_revision(plan, target)
        plan['strategy_update_decision'] = {
            'expected_evidence_gain': 'Resolve the missing matched endpoint.',
            'stop_condition': 'One bounded check against the existing 0.01 eV threshold.'}
        validate_revision(plan, target)
        plan['revision_context']['scope_changes'] = [{'from_target': 'stability', 'to_target': 'activity'}]
        with self.assertRaises(ValueError):
            validate_revision(plan, target)
        plan['revision_context']['scope_changes'][0]['reason'] = 'Authorized separate thermodynamic target.'
        validate_revision(plan, target)
        plan['updated_prioritization']['recommended_order'] = []
        plan['strategy_update_decision'] = {'decision': 'stop_or_finalize'}
        validate_revision(plan, target)

    def test_revision_accepts_result_with_or_without_followup_literature(self):
        updater = module("SKILL/strategy/update-strategies-from-manuscript/scripts/update_strategies_from_manuscript.py", "followup_revision_test")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan, result, paper = (root / name for name in ("plan.py", "outcome.json", "paper.json"))
            contents = ["generated_strategies = " + repr(strategy_plan()),
                        json.dumps({"strategy_id": "S1", "outcome": "replace_strategy"}),
                        json.dumps({"doi": "10.1234/example", "finding": "Contrary literature evidence"})]
            for path, content in zip((plan, result, paper), contents):
                path.write_text(content)
            for supporting in ([], [paper]):
                argv = ["revise", "--original-strategies", str(plan), "--result", str(result)]
                for path in supporting:
                    argv.extend(["--supporting-artifact", str(path)])
                with patch.object(sys, "argv", argv):
                    args = updater.parse_args()
                payload = updater.build_payload(args)
                prompt = payload["input"][0]["content"][0]["text"]
                self.assertIn(contents[0], prompt)
                self.assertIn(contents[1], prompt)
                self.assertEqual(contents[2] in prompt, bool(supporting))
            self.assertEqual([path.read_text() for path in (plan, result, paper)], contents)
            self.assertEqual(len(list(root.iterdir())), 3)

    def test_generation_reads_claim_from_saved_extraction_response(self):
        generator = module("SKILL/strategy/generate-strategies/scripts/generate_strategies.py", "response_claim_test")
        text = ("- author_reported_claim\n  - statement: A bounded claim\n"
                "  - source_locations:\n    - abstract: Abstract evidence\n"
                "    - conclusion: Conclusion evidence\n")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "response.json"
            path.write_text(json.dumps({"status": "completed", "output": [
                {"type": "reasoning", "encrypted_content": "irrelevant metadata"},
                {"type": "message", "content": [{"type": "output_text", "text": text}]}]}))
            self.assertEqual(generator.read_artifact(path), text)
            claim = generator.parse_author_reported_claim(path)
            self.assertEqual(claim["statement"], "A bounded claim")
            self.assertEqual(claim["source_locations"]["abstract"], "Abstract evidence")
            path.write_text(text)
            self.assertEqual(generator.parse_author_reported_claim(path), claim)

    def test_literal_reader_never_executes_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "plan.py"
            p.write_text("generated_strategies = " + repr(strategy_plan()))
            self.assertEqual(load_plan(p), strategy_plan())
            p.write_text("generated_strategies = dict()")
            with self.assertRaises(ValueError):
                load_plan(p)

    def test_shared_validation_preserves_claim_and_queue(self):
        plan = strategy_plan()
        validate_plan(plan, plan["target_task"])
        for mutate in (lambda p: p["prioritization"].update(recommended_order=["missing"]),
                       lambda p: p["strategies"].append(p["strategies"][0]),
                       lambda p: p["strategies"][0]["experiment"]["computational"].update(procedures=[])):
            bad = copy.deepcopy(plan)
            mutate(bad)
            with self.assertRaises(ValueError):
                validate_plan(bad, plan["target_task"])
        with self.assertRaises(ValueError):
            validate_plan(plan, {"statement": "stronger claim"})

    def test_selection_uses_declared_order_and_embedded_status(self):
        selector = module("SKILL/strategy/select-next-strategy/scripts/select_next_strategy.py", "queue_test")
        plan = strategy_plan()
        second = copy.deepcopy(plan["strategies"][0])
        second.update(strategy_id="S2", status="completed")
        plan["strategies"].append(second)
        plan["prioritization"]["recommended_order"] = ["S2", "S1"]
        result = selector.select(plan)
        self.assertEqual(result["selected_strategy_id"], "S1")
        self.assertEqual(result["cannot_prove"], ["kinetics"])
        self.assertEqual(len(result["skipped_strategies"]), 1)
        plan["prioritization"]["recommended_order"] = ["S3"]
        with self.assertRaises(ValueError):
            selector.select(plan)

    def test_generation_entrypoint_retains_claim_checks(self):
        generator = module("SKILL/strategy/generate-strategies/scripts/generate_strategies.py", "generation_test")
        text = "generated_strategies = " + repr(strategy_plan())
        generator.validate_generated_output(text, "A bounded claim", None)
        with self.assertRaises(SystemExit):
            generator.validate_generated_output(text, "A different claim", None)
        updater = module("SKILL/strategy/update-strategies-from-manuscript/scripts/update_strategies_from_manuscript.py", "revision_test")
        self.assertTrue(callable(updater.main))

    @unittest.skipUnless((ROOT / "project/mg/strategy/generated_strategies.py").is_file(), "Historical plan unavailable")
    def test_historical_queue_uses_explicit_base_for_delta_revisions(self):
        selector = module("SKILL/strategy/select-next-strategy/scripts/select_next_strategy.py", "history_queue_test")
        original = load_plan(ROOT / "project/mg/strategy/generated_strategies.py")
        self.assertEqual(selector.select(original)["selected_strategy_id"], "S1")
        for path in sorted((ROOT / "project/mg/strategy/updates").glob("*.py")):
            plan = load_plan(path)
            ids = {s["strategy_id"] for s in plan["updated_strategies"]}
            missing = set(plan["updated_prioritization"]["recommended_order"]) - ids
            result = selector.select(plan, base_plan=original if missing else None)
            self.assertEqual(result["selected_strategy_id"], plan["updated_prioritization"]["recommended_order"][0])


class BookkeepingTests(unittest.TestCase):
    def test_her_one_file_preserves_archived_numerics(self):
        relative = "SKILL/analysis/assemble-alkaline-her-descriptors/scripts/compute_alkaline_her_descriptors.py"
        current = module(relative, "her_test")
        old = types.ModuleType("archived_her")
        old.__file__ = str(ROOT / relative)
        with tarfile.open(ROOT / "project/mesa_refactor/pre_cross_skill_cleanup_20261010.tar.gz") as archive:
            exec(compile(archive.extractfile(relative).read(), old.__file__, "exec"), old.__dict__)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inp = root / "input.json"
            states = {name: {"free_energy_ev": value, "evidence_acceptance_state": "accepted"}
                      for name, value in zip(current.REQUIRED_STATES, [-10, -12, -11, -10.5, -12.2, -11])}
            inp.write_text(json.dumps({"motifs": [{"motif": "site", "states": states}],
                "references": {"H2": {"free_energy_ev": -1}, "H2O": {"free_energy_ev": -2}}}))
            args = argparse.Namespace(input=inp, outdir=root / "old", ph=14, potential_rhe=0,
                                      h2o_reference_correction_ev=0, oh_penalty_offset_ev=0.5, export_tables=False)
            for label, engine in (("old", old), ("new", current)):
                args.outdir = root / label
                with patch.object(engine, "parse_args", return_value=args):
                    engine.main()
            self.assertEqual(json.loads((root / "old/alkaline_her_bookkeeping.json").read_text()),
                             json.loads((root / "new/alkaline_her_bookkeeping.json").read_text()))
            self.assertEqual(len(list((root / "old").iterdir())), 6)
            self.assertEqual(len(list((root / "new").iterdir())), 1)


@unittest.skipUnless(importlib.util.find_spec("ase") and importlib.util.find_spec("yaml"), "Requires modeling runtime")
class SamplingTests(unittest.TestCase):
    def test_sampling_localization_and_failure_evidence(self):
        sampler = module("SKILL/modeling/place-adsorbates-with-adsorbdiff/scripts/sample.py", "sampling_test")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").touch()
            config, checkpoint, data = root / "config.yml", root / "model.pt", root / "data"
            config.write_text("task: {}\noptim: {batch_size: 2}\ndataset: [{src: old-training-path}]\n")
            checkpoint.write_bytes(b"test fixture, not model weights")
            data.mkdir()
            output = root / "out"
            plan = sampler.prepare(root, config, data, checkpoint, output, 7, True)
            self.assertEqual(plan["settings"]["optim"]["batch_size"], 2)
            self.assertEqual(plan["settings"]["dataset"], [{}])
            self.assertFalse(output.exists())
            with patch.object(sampler.subprocess, "run"):
                result = sampler.run(plan, root, output)
            self.assertEqual(result["status"], "failure")
            self.assertTrue((output / "sampling.json").is_file())
            with self.assertRaises(FileExistsError):
                sampler.run(plan, root, output)

    def test_sampling_preserves_valid_trajectory(self):
        from ase import Atoms
        from ase.io import write
        sampler = module("SKILL/modeling/place-adsorbates-with-adsorbdiff/scripts/sample.py", "sampling_success_test")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "out"
            def fake(*args, **kwargs):
                samples = output / "samples"
                samples.mkdir()
                write(samples / "sample.traj", Atoms("H", cell=[8, 8, 8]))
            plan = {"settings": {}, "command": [], "errors": []}
            with patch.object(sampler.subprocess, "run", side_effect=fake):
                result = sampler.run(plan, root, output)
            self.assertEqual(result["status"], "success")
            self.assertEqual(len(result["trajectories"]), 1)
            self.assertFalse(list(output.glob("*.yml")))
