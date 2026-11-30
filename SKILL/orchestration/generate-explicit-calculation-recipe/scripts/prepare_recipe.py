#!/usr/bin/env python3
"""One entry point for recipe translation and dependency planning."""
import argparse
import subprocess
import sys
from pathlib import Path

from generate_explicit_recipe import attach_next_run, find_computational, load_json, source_fingerprint


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strategy", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--next-run", type=Path)
    parser.add_argument("--model")
    parser.add_argument("--batch-size", type=int, default=4)
    args = parser.parse_args(argv)
    scripts = Path(__file__).resolve().parent
    data = attach_next_run(load_json(args.strategy), args.next_run)
    source = find_computational(data)["procedures"]
    if (args.out / "recipe_index.json").exists():
        index = load_json(args.out / "recipe_index.json")
        if index.get("source_fingerprint") != source_fingerprint(data):
            parser.error("Recipe source changed or legacy root has no fingerprint; preserve it and use a new output root")
    if args.out.exists():
        folders = sorted(args.out.glob("P[0-9][0-9][0-9]"))
        if len(folders) != len(source) or any(load_json(folder / "procedure.json") != {"source_text": text}
                                             for folder, text in zip(folders, source)):
            parser.error("Existing recipe root differs from the selected procedures; use a new output root")
    else:
        subprocess.run([sys.executable, str(scripts / "generate_explicit_recipe.py"),
                        "--strategy", str(args.strategy), "--out", str(args.out)], check=True)
    common = ["--strategy", str(args.strategy), "--recipe-root", str(args.out)]
    if args.next_run:
        common += ["--next-run", str(args.next_run)]
    if args.model:
        common += ["--model", args.model]
    if not (args.out / "recipe_index.json").exists():
        subprocess.run([sys.executable, str(scripts / "map_strategy_to_procedures.py"), *common], check=True)
        subprocess.run([sys.executable, str(scripts / "classify_procedure_information.py"), *common,
                        "--batch-size", str(args.batch_size)], check=True)
    if not (args.out / "execution_plan.json").exists():
        command = [sys.executable, str(scripts.parents[1] / "plan-recipe-execution/scripts/plan_recipe_execution.py"),
                   "--recipe-root", str(args.out)]
        if args.model:
            command += ["--model", args.model]
        subprocess.run(command, check=True)
    print(args.out / "execution_plan.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
