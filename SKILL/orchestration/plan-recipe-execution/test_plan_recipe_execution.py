from __future__ import annotations

import importlib.util
import unittest
import json
import tempfile
from pathlib import Path


SCRIPT = Path(__file__).parent / "scripts" / "plan_recipe_execution.py"
SPEC = importlib.util.spec_from_file_location("plan_recipe_execution", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def calculations(*refs: str) -> list[dict[str, str]]:
    return [{"calculation_ref": ref} for ref in refs]


def contract(consumer: str, *, depends_on=None, requires=None) -> dict[str, object]:
    return {
        "consumer": consumer,
        "depends_on": list(depends_on or []),
        "requires": list(requires or []),
    }


def unit(key: str, contracts: list[dict[str, object]], *, produces=None) -> dict[str, object]:
    return {
        "unit_key": key,
        "task": f"Run {key}",
        "consumer_contracts": contracts,
        "produces": list(produces or [f"{key} output"]),
    }


class DependencySeparabilityTests(unittest.TestCase):
    def test_compact_and_legacy_index_discovery_and_new_paths(self):
        for layout in ("P001/C001", "P001/calculations/C001"):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                folder = root / layout
                folder.mkdir(parents=True)
                (folder / "recipe.json").write_text(json.dumps({"procedure_id": "P001", "calculation_id": "C001"}))
                index = {"strategy_id": "S1", "procedures": [{"procedure_id": "P001", "calculations": [
                    {"calculation_id": "C001", "folder": layout}]}]}
                (root / "recipe_index.json").write_text(json.dumps(index))
                loaded, records = MODULE.load_calculations(root)
                units = MODULE.validate_units({"units": [unit("one", [contract("P001/C001")])]}, records)
                plan = MODULE.finalize_plan(loaded, units)
                self.assertEqual(plan["execution_units"][0]["execution_dir"], layout + "/E001")
                extra = root / "P002/C001"
                extra.mkdir(parents=True)
                (extra / "recipe.json").write_text('{}')
                with self.assertRaisesRegex(SystemExit, "exactly cover"):
                    MODULE.load_calculations(root)

    def test_prompt_collects_prerequisites_per_consumer(self):
        prompt = MODULE.build_prompt(calculations("P001/C001"))

        unit_shape = prompt["output_shape"]["units"][0]
        self.assertIn("consumer_contracts", unit_shape)
        self.assertNotIn("depends_on", unit_shape)
        self.assertNotIn("requires", unit_shape)

    def test_accepts_shared_unit_with_identical_prerequisite_contracts(self):
        payload = {
            "units": [
                unit(
                    "shared",
                    [
                        contract("P001/C001", requires=["common input"]),
                        contract("P001/C002", requires=["common input"]),
                    ],
                )
            ]
        }

        validated = MODULE.validate_units(
            payload, calculations("P001/C001", "P001/C002")
        )

        self.assertEqual(validated[0]["consumers"], ["P001/C001", "P001/C002"])
        self.assertEqual(validated[0]["requires"], ["common input"])

    def test_rejects_shared_unit_with_different_dependencies(self):
        payload = {
            "units": [
                unit("source_a", [contract("P001/C001")]),
                unit("source_b", [contract("P001/C002")]),
                unit(
                    "overcoupled",
                    [
                        contract("P002/C001", depends_on=["source_a"]),
                        contract("P002/C002", depends_on=["source_b"]),
                    ],
                ),
            ]
        }

        with self.assertRaisesRegex(SystemExit, "different prerequisite contracts"):
            MODULE.validate_units(
                payload,
                calculations("P001/C001", "P001/C002", "P002/C001", "P002/C002"),
            )

    def test_rejects_shared_unit_with_different_required_artifacts(self):
        payload = {
            "units": [
                unit(
                    "overcoupled",
                    [
                        contract("P001/C001", requires=["input A"]),
                        contract("P001/C002", requires=["input B"]),
                    ],
                )
            ]
        }

        with self.assertRaisesRegex(SystemExit, "different prerequisite contracts"):
            MODULE.validate_units(
                payload, calculations("P001/C001", "P001/C002")
            )

    def test_contract_comparison_is_order_independent(self):
        payload = {
            "units": [
                unit(
                    "shared",
                    [
                        contract(
                            "P001/C001",
                            depends_on=["source_a", "source_b"],
                            requires=["input A", "input B"],
                        ),
                        contract(
                            "P001/C002",
                            depends_on=["source_b", "source_a"],
                            requires=["input B", "input A"],
                        ),
                    ],
                ),
                unit("source_a", [contract("P002/C001")]),
                unit("source_b", [contract("P002/C002")]),
            ]
        }

        validated = MODULE.validate_units(
            payload,
            calculations("P001/C001", "P001/C002", "P002/C001", "P002/C002"),
        )

        self.assertEqual(validated[0]["depends_on"], ["source_a", "source_b"])

    def test_independent_units_preserve_distinct_dependency_branches(self):
        payload = {
            "units": [
                unit("source_a", [contract("P001/C001")]),
                unit("source_b", [contract("P001/C002")]),
                unit(
                    "consumer_a",
                    [contract("P002/C001", depends_on=["source_a"])],
                ),
                unit(
                    "consumer_b",
                    [contract("P002/C002", depends_on=["source_b"])],
                ),
            ]
        }

        validated = MODULE.validate_units(
            payload,
            calculations("P001/C001", "P001/C002", "P002/C001", "P002/C002"),
        )
        ordered = MODULE.topological_order(validated)

        dependencies = {item["unit_key"]: item["depends_on"] for item in ordered}
        self.assertEqual(dependencies["consumer_a"], ["source_a"])
        self.assertEqual(dependencies["consumer_b"], ["source_b"])

    def test_final_plan_keeps_the_existing_execution_unit_schema(self):
        payload = {
            "units": [
                unit(
                    "shared",
                    [
                        contract("P001/C001", requires=["common input"]),
                        contract("P001/C002", requires=["common input"]),
                    ],
                )
            ]
        }
        validated = MODULE.validate_units(
            payload, calculations("P001/C001", "P001/C002")
        )

        plan = MODULE.finalize_plan({"strategy_id": "S1"}, validated)
        self.assertEqual(plan["execution_units"][0]["execution_dir"], "E001")

        self.assertEqual(
            set(plan["execution_units"][0]),
            {
                "execution_id",
                "task",
                "consumers",
                "depends_on",
                "requires",
                "produces",
                "execution_dir",
            },
        )


if __name__ == "__main__":
    unittest.main()
