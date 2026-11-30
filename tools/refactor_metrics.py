#!/usr/bin/env python3
"""Count maintained source and comparable output trees without reading logs."""
import argparse
import hashlib
import json
from pathlib import Path

EXCLUDED = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", "site-packages"}
VENDOR = ("SKILL/modeling/place-adsorbates-with-adsorbdiff/assets/AdsorbDiff/",)


def inventory(root):
    root = Path(root).resolve()
    files = {}
    # Explicit owned roots exclude installed tools, conda envs, PDFs and results.
    for name in ("SKILL", "ENVIRONMENT", "DEPENDENCY/tools", "tools", "tests"):
        for path in (root / name).rglob("*"):
            rel = path.relative_to(root).as_posix()
            if not path.is_file() or path.is_symlink() or EXCLUDED.intersection(path.parts):
                continue
            if rel.startswith(VENDOR) or rel.startswith("DEPENDENCY/tools/pandoc/"):
                continue
            if path.suffix != ".py" and path.name != "SKILL.md":
                continue
            data = path.read_bytes()
            files[rel] = {"lines": len(data.splitlines()), "sha256": hashlib.sha256(data).hexdigest()}
    return {"root": str(root), "skills": sum(p.startswith("SKILL/") and p.endswith("/SKILL.md") for p in files),
            "lines": sum(v["lines"] for v in files.values()),
            "skill_tree_lines": sum(v["lines"] for p, v in files.items() if p.startswith("SKILL/")),
            "files": files}


def outputs(root):
    # Count names only. Never read scientific logs or credential contents.
    return sorted(str(p.relative_to(root)) for p in Path(root).rglob("*") if p.is_file() and not EXCLUDED.intersection(p.parts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--baseline-root", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--save-baseline", type=Path)
    parser.add_argument("--old-outputs", type=Path)
    parser.add_argument("--new-outputs", type=Path)
    args = parser.parse_args()
    current = inventory(args.root)
    baseline = json.loads(args.baseline.read_text()) if args.baseline else inventory(args.baseline_root) if args.baseline_root else None
    if args.save_baseline:
        if baseline is None or args.save_baseline.exists():
            parser.error("Saving requires a baseline root and an unused baseline path")
        args.save_baseline.parent.mkdir(parents=True, exist_ok=True)
        args.save_baseline.write_text(json.dumps(baseline, indent=2) + "\n")
    result = {k: current[k] for k in ("skills", "lines", "skill_tree_lines")}
    if baseline:
        result["baseline"] = {k: baseline[k] for k in result.copy()}
        result["ratios"] = {k: current[k] / baseline[k] for k in ("skills", "lines", "skill_tree_lines")}
    if bool(args.old_outputs) != bool(args.new_outputs):
        parser.error("Provide both output roots for the same workload")
    if args.old_outputs:
        old, new = outputs(args.old_outputs), outputs(args.new_outputs)
        result["outputs"] = {"old": len(old), "new": len(new), "ratio": len(new) / len(old) if old else None}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
