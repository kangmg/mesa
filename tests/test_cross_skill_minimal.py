"""Cross-domain contracts, using local synthetic fixtures and no paid services."""
import argparse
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


def module(relative, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


@unittest.skipUnless((ROOT / "project/mesa_refactor/pre_cross_skill_cleanup_20261010.tar.gz").is_file(),
                     "Requires recovery archive")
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
