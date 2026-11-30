#!/usr/bin/env python3
"""Run owned unittest/pytest suites in isolation; emit no persistent reports."""
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from refactor_metrics import inventory


def main():
    root = Path(__file__).resolve().parents[1]
    owned = inventory(root)["files"]
    sources = [root / name for name in owned if name.endswith(".py")]
    for path in sources:
        ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    suites = sorted({p.parent for p in sources if p.name.startswith("test")})
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env["PYTHONPATH"] = os.pathsep.join([str(root / "ENVIRONMENT/build_tools"),
                                        str(root / "SKILL/_shared"), env.get("PYTHONPATH", "")])
    results = []
    for suite in suites:
        function_tests = any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                             and node.name.startswith("test_")
                             for path in suite.glob("test*.py")
                             for node in ast.parse(path.read_text()).body)
        command = (["pytest", "-q", "-p", "no:cacheprovider", str(suite)] if function_tests
                   else ["unittest", "discover", "-s", str(suite)])
        local_env = dict(env, PYTHONPATH=str(suite.parent) + os.pathsep + env["PYTHONPATH"])
        run = subprocess.run([sys.executable, "-m", *command],
                             cwd=root, env=local_env, capture_output=True, text=True)
        output = run.stdout + run.stderr
        count = re.search(r"Ran (\d+) tests?", output)
        skipped = re.search(r"skipped=(\d+)", output)
        if function_tests:
            counts = re.findall(r"(\d+) (passed|failed|skipped|error)", output)
            count_value = sum(int(n) for n, _ in counts)
            skipped_value = sum(int(n) for n, status in counts if status == "skipped")
        else:
            count_value = int(count[1]) if count else 0
            skipped_value = int(skipped[1]) if skipped else 0
        result = {"suite": str(suite.relative_to(root)), "tests": count_value,
                  "skipped": skipped_value, "returncode": run.returncode}
        results.append(result)
        print(json.dumps(result), flush=True)
        if run.returncode or not result["tests"]:
            print(output, file=sys.stderr)
    failed = any(r["returncode"] or not r["tests"] for r in results)
    skipped = sum(r["skipped"] for r in results)
    print(json.dumps({"syntax_checked": len(sources), "suites": len(results),
                      "tests": sum(r["tests"] for r in results), "skipped": skipped,
                      "status": "failed" if failed else "incomplete" if skipped else "passed"}))
    return 1 if failed else 2 if skipped else 0


if __name__ == "__main__":
    raise SystemExit(main())
