import importlib.util
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("execution", ROOT / "SKILL/orchestration/delegate-strategy-execution/scripts/execution.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ExecutionTest(unittest.TestCase):
    calculation_folder = "P001/calculations/C001"
    shared_folder = "shared_execution/E001"
    unit_folder = "P001/calculations/C001/execution/units/E002"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        folder = self.root / self.calculation_folder
        folder.mkdir(parents=True)
        (folder / "recipe.json").write_text('{}')
        (self.root / "recipe_index.json").write_text(json.dumps({"procedures": [{"procedure_id": "P001", "calculations": [{"calculation_id": "C001", "folder": self.calculation_folder}]}]}))
        (self.root / "execution_plan.json").write_text(json.dumps({"execution_units": [
            {"execution_id": "E001", "execution_dir": self.shared_folder, "consumers": ["P001/C001"], "depends_on": []},
            {"execution_id": "E002", "execution_dir": self.unit_folder, "consumers": ["P001/C001"], "depends_on": ["E001"]}]}))
        self.execution = module.Execution(self.root)

    def record(self, eid, status="completed", verdict="pass", decision="no_repair", attempt=0):
        folder = self.execution.attempt_dir(eid, attempt)
        folder.mkdir(parents=True, exist_ok=True)
        output = folder / "result.json"
        output.write_text('{}')
        data = {"input_artifacts": [], "output_artifacts": [str(output)], "execution_status": status,
                "verdict": verdict, "decision": decision, "reason": "Explicit result check", "diagnostic_method": "test",
                "skill_or_script_used": "test", "command": ["test"]}
        self.execution.record(eid, data, attempt)
        return data

    def test_ready_dependency_and_idempotent_aggregation(self):
        self.assertEqual(self.execution.ready()["ready"], ["E001"])
        self.record("E001")
        self.assertEqual(self.execution.ready()["ready"], ["E002"])
        self.record("E002")
        self.execution.aggregate()
        self.execution.aggregate()
        self.assertEqual(module.read(self.root / "P001/procedure_diagnosis.json")["verdict"], "pass")

    def test_failure_and_missing_output_do_not_release_dependency(self):
        self.record("E001", "failed", "fail")
        self.assertNotIn("E002", self.execution.ready()["ready"])

    def test_repair_chain_and_finalized_record_preservation(self):
        self.record("E001", "failed", "fail", "repair_once")
        data = self.record("E001", attempt=1)
        self.assertEqual(self.execution.terminal("E001")[0].name, "E001-R1")
        with self.assertRaises(ValueError):
            self.execution.record("E001", dict(data, verdict="fail"), 1)
        with self.assertRaises(ValueError):
            self.execution.record("E001", data, 3)

    def test_rejects_plan_path_escape(self):
        plan = module.read(self.root / "execution_plan.json")
        plan["execution_units"][0]["execution_dir"] = "../escape"
        (self.root / "execution_plan.json").write_text(json.dumps(plan))
        with self.assertRaises(ValueError):
            module.Execution(self.root)

    def test_record_cannot_bypass_dependencies(self):
        with self.assertRaisesRegex(ValueError, "Dependency"):
            self.record("E002")

    def test_deleted_output_blocks_consumers(self):
        data = self.record("E001")
        Path(data["output_artifacts"][0]).unlink()
        self.assertNotIn("E002", self.execution.ready()["ready"])
        with self.assertRaisesRegex(ValueError, "Dependency"):
            self.record("E002")

    def test_wrong_provenance_rejected(self):
        self.record("E001")
        path = self.execution.attempt_dir("E001") / "execution_diagnosis.json"
        value = module.read(path)
        value["source_manifest"] = str(self.root / "unrelated.json")
        path.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.execution.terminal("E001")

    def test_incomplete_repair_not_terminal(self):
        self.record("E001", "failed", "fail", "repair_once")
        self.record("E001", attempt=1)
        (self.execution.attempt_dir("E001", 1) / "repair_outcome.json").unlink()
        self.assertIsNone(self.execution.terminal("E001"))

    def test_restart_reconstructs_repair_and_downstream_aggregation(self):
        self.record("E001", "failed", "fail", "repair_once")
        original = self.execution.attempt_dir("E001")
        snapshot = {p.name: p.read_bytes() for p in original.iterdir() if p.is_file()}
        self.execution = module.Execution(self.root)
        self.assertNotIn("E002", self.execution.ready()["ready"])
        self.record("E001", attempt=1)
        self.execution = module.Execution(self.root)
        self.assertEqual(self.execution.ready()["ready"], ["E002"])
        self.record("E002")
        self.execution = module.Execution(self.root)
        self.execution.aggregate()
        self.assertEqual(module.read(self.root / "P001/procedure_diagnosis.json")["verdict"], "pass")
        self.assertEqual(snapshot, {p.name: p.read_bytes() for p in original.iterdir() if p.is_file()})

    def test_ready_and_aggregate_read_each_terminal_once(self):
        self.record("E001")
        self.record("E002")
        for action in (self.execution.ready, self.execution.aggregate):
            with patch.object(self.execution, "terminal", wraps=self.execution.terminal) as terminal:
                action()
                self.assertEqual(terminal.call_count, 2)

    def test_warn_permission_is_consistent_for_dispatch_and_record(self):
        self.record("E001", verdict="warn")
        self.assertNotIn("E002", self.execution.ready()["ready"])
        self.assertIn("E002", self.execution.ready(allow_warn=True)["ready"])
        with self.assertRaisesRegex(ValueError, "Dependency"):
            self.record("E002")
        folder = self.execution.attempt_dir("E002")
        data = {"input_artifacts": [], "output_artifacts": [str(folder / "result.json")],
                "execution_status": "completed", "verdict": "pass", "decision": "no_repair",
                "reason": "Explicit caveated input", "diagnostic_method": "test",
                "skill_or_script_used": "test", "command": ["test"]}
        self.execution.record("E002", data, allow_warn=True)
        self.execution.aggregate()
        self.assertEqual(module.read(self.root / "P001/procedure_diagnosis.json")["verdict"], "warn")
        diagnosis = module.read(self.root / "P001/procedure_diagnosis.json")
        self.assertEqual(diagnosis['execution_gaps'], [])
        self.assertTrue(diagnosis['findings'])
        self.assertEqual(module.read(self.root / 'P001/repair_decision.json')['decision'], 'no_repair')

    def test_explicit_escalation_remains_a_gap(self):
        self.record('E001')
        self.record('E002', verdict='warn', decision='escalate')
        self.execution.aggregate()
        diagnosis = module.read(self.root / 'P001/procedure_diagnosis.json')
        self.assertEqual(len(diagnosis['execution_gaps']), 1)
        self.assertEqual(module.read(self.root / 'P001/repair_decision.json')['targeted_execution_gaps'], ['E002'])

    def test_failed_e_remains_a_gap(self):
        self.record('E001')
        self.record('E002', status='failed', verdict='fail')
        self.execution.aggregate()
        self.assertTrue(module.read(self.root / 'P001/procedure_diagnosis.json')['execution_gaps'])
        self.assertEqual(module.read(self.root / 'P001/repair_decision.json')['decision'], 'escalate')

    def test_stale_c_manifest_does_not_finalize_incomplete_e(self):
        self.record("E001")
        path = self.execution.calculation_manifest(self.root / self.calculation_folder / "recipe.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{}')
        self.execution.aggregate()
        self.assertFalse((self.root / "P001/procedure_diagnosis.json").exists())


class CompactExecutionTest(ExecutionTest):
    calculation_folder = "P001/C001"
    shared_folder = "E001"
    unit_folder = "P001/C001/E002"

    def test_no_wrapper_directories_after_aggregation(self):
        self.record("E001")
        self.record("E002")
        self.execution.aggregate()
        self.assertTrue((self.root / "P001/C001/execution_manifest.json").is_file())
        self.assertFalse(any(p.name in {"calculations", "execution", "units", "shared_execution"}
                             for p in self.root.rglob("*") if p.is_dir()))


if __name__ == "__main__":
    unittest.main()
