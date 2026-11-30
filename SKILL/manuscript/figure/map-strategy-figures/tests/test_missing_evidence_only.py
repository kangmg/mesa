from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_ROOT / "scripts/map_strategy_figures.py"


def load_mapper():
    spec = importlib.util.spec_from_file_location("map_strategy_figures", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


class MissingEvidenceOnlyTest(unittest.TestCase):
    def test_compact_manifest_and_missing_evidence_are_consumed(self):
        mapper = load_mapper()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "P001/C001"
            write_json(folder / "execution_manifest.json", {"output_artifacts": ["energy.json"]})
            write_json(folder / "missing_evidence.json", {"status": "excluded",
                "requirements": [{"missing_artifacts": ["energy"], "reason": "Not computed"}]})
            entry = {"calc_dir": folder, "manifest": {"output_artifacts": []}}
            self.assertEqual(mapper.missing_files(entry), [folder / "missing_evidence.json"])

    def test_only_missing_evidence_blocks(self) -> None:
        mapper = load_mapper()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            calculations = [
                ("P001", "C001", "structure_model_build", "Build model structures", "failed"),
                ("P002", "C001", "free_energy_diagram_assembly", "Build free-energy diagram", "excluded"),
                ("P003", "C001", "charge_transfer_analysis", "Compute charge density difference", "accepted"),
                ("P004", "C001", "projected_dos_analysis", "Compute projected DOS", "accepted"),
            ]
            procedures = []
            for pid, cid, role, title, acceptance in calculations:
                folder = f"{pid}/calculations/{cid}"
                procedures.append({
                    "procedure_id": pid,
                    "source_text": title,
                    "calculations": [{
                        "calculation_id": cid,
                        "folder": folder,
                        "calculation_title": title,
                        "recipe_role": role,
                    }],
                })
                write_json(root / folder / "execution/execution_manifest.json", {
                    "acceptance_state": acceptance,
                    "validation_status": acceptance,
                    "caveats": [f"upstream state is {acceptance}"],
                    "output_artifacts": [f"outputs/{pid}.json"],
                })

            write_json(root / "P003/calculations/C001/execution/missing_evidence.json", {
                "status": "excluded",
                "reason": "Charge-density grids are missing.",
                "requirements": [{"missing_artifacts": ["charge_density_grid"], "reason": "Charge-density grids are missing."}],
            })
            write_json(root / "P004/calculations/C001/execution/missing_evidence.json", {
                "status": "unresolved",
                "requirements": [{"missing_artifacts": ["projector_data"], "reason": "Projector data are missing."}],
            })

            index = {"strategy_id": "S_test", "procedures": procedures}
            intents = [
                {"figure_type": "Computational model structures", "level": "must_have"},
                {"figure_type": "Free-energy diagram", "level": "must_have"},
                {"figure_type": "Charge density difference", "level": "useful"},
                {"figure_type": "Projected density of states", "level": "useful"},
                {"figure_type": "Custom overview", "level": "supplementary"},
            ]
            mapping = mapper.build_mapping({"strategy_id": "S_test"}, index, root, intents, 12)

            by_type = {figure["figure_type"]: figure for figure in mapping["figures"]}
            self.assertEqual(by_type["Computational model structures"]["status"], "mapped")
            self.assertEqual(by_type["Free-energy diagram"]["status"], "mapped")
            self.assertEqual(by_type["Charge density difference"]["status"], "blocked")
            self.assertEqual(by_type["Projected density of states"]["status"], "blocked")
            self.assertEqual(by_type["Custom overview"]["status"], "mapped")
            self.assertFalse(by_type["Custom overview"]["grounding"]["matched"])
            self.assertEqual(len(mapping["blockers"]), 2)

    def test_old_status_policy_code_is_absent(self) -> None:
        source = SCRIPT.read_text(encoding="utf-8")
        for forbidden in (
            "GOOD_STATUSES",
            "BAD_STATUSES",
            "STATUS_ORDER",
            "entry_status",
            "status_for_entries",
            "resolve_mathematical_redundancy",
            "acceptance_state",
            "validation_status",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
