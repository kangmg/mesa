"""Initialization remains scoped, with no retired artifact lifecycle."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "DEPENDENCY/tools"))
from mesa_env_support.cli import build_parser
from mesa_env_support.common import load_registry, runtime_for_skill


class RepositoryContractTests(unittest.TestCase):
    def test_active_skills_and_aliases_have_live_runtime_owners(self):
        registry = load_registry()
        names = {p.parent.name for p in (ROOT / "SKILL").rglob("SKILL.md")}
        aliases = json.loads((ROOT / "SKILL/aliases.json").read_text())
        self.assertTrue(set(aliases["aliases"].values()) <= names)
        self.assertFalse(set(aliases["retired"]) & names)
        for name in names | set(aliases["aliases"]):
            with self.subTest(skill=name):
                self.assertIn(runtime_for_skill(registry, name), registry["runtimes"])

    def test_retired_control_commands_are_not_accepted(self):
        parser = build_parser()
        for command in ("handoff", "analyze-nondeterministic", "notify", "status",
                        "generate-runtime-plan", "execute-runtime-plan", "nd-analyze",
                        "plan-runtime", "run-runtime-plan"):
            with self.subTest(command=command), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    parser.parse_args([command])
                self.assertEqual(caught.exception.code, 2)

    def test_local_uma_does_not_require_queue_submission(self):
        registry = load_registry()
        self.assertNotIn("qsub", registry["runtimes"]["mesa-uma"].get("check_tools", []))


if __name__ == "__main__":
    unittest.main()
