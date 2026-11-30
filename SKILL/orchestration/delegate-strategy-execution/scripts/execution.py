#!/usr/bin/env python3
"""Deterministic E/C/P provenance and ready-work inspection; never runs science."""
import argparse
import json
import sys
from pathlib import Path


def read(path):
    value = json.loads(Path(path).read_text())
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return value


def immutable(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, indent=2, sort_keys=True) + "\n"
    try:
        with path.open("x") as handle:
            handle.write(payload)
    except FileExistsError:
        if read(path) != value:
            raise ValueError(f"Finalized artifact differs: {path}")


class Execution:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.plan = self.root / "execution_plan.json"
        self.index = read(self.root / "recipe_index.json")
        units = read(self.plan)["execution_units"]
        self.units = {u["execution_id"]: u for u in units}
        if len(self.units) != len(units):
            raise ValueError("Duplicate execution IDs")
        self.recipes = {}
        for procedure in self.index["procedures"]:
            for c in procedure["calculations"]:
                ref = procedure["procedure_id"] + "/" + c["calculation_id"]
                self.recipes[ref] = self.local(c["folder"]) / "recipe.json"
                read(self.recipes[ref])
        seen = set()
        directories = set()
        for unit in units:
            directory = self.local(unit["execution_dir"])
            if directory in directories or not set(unit["depends_on"]) <= seen:
                raise ValueError("Plan must be topological with unique execution directories")
            if not unit["consumers"] or not set(unit["consumers"]) <= self.recipes.keys():
                raise ValueError("Unknown or missing consumer")
            directories.add(directory)
            seen.add(unit["execution_id"])

    def local(self, value):
        path = (self.root / value).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Path escapes recipe root")
        return path

    def attempt_dir(self, eid, attempt=0):
        base = self.local(self.units[eid]["execution_dir"])
        return base if attempt == 0 else base.with_name(base.name + f"-R{attempt}")

    def terminal(self, eid):
        for attempt in range(3):
            folder = self.attempt_dir(eid, attempt)
            paths = [folder / name for name in ("execution_manifest.json", "execution_diagnosis.json", "repair_decision.json")]
            if not all(p.exists() for p in paths):
                return None
            manifest, diagnosis, decision = map(read, paths)
            if any(d.get("execution_unit_id") != eid for d in (manifest, diagnosis, decision)):
                raise ValueError(f"Mismatched E records: {folder}")
            links = ((diagnosis.get("source_manifest"), paths[0]),
                     (decision.get("source_manifest"), paths[0]),
                     (decision.get("source_diagnosis"), paths[1]))
            if any(not source or Path(source).resolve() != target for source, target in links):
                raise ValueError(f"Mismatched provenance links: {folder}")
            if attempt:
                outcome_path = folder / "repair_outcome.json"
                if not outcome_path.exists():
                    return None
                outcome = read(outcome_path)
                if (outcome.get("execution_unit_id") != eid or outcome.get("attempt_id") != folder.name
                        or outcome.get("source_diagnosis") != str(paths[1])):
                    raise ValueError(f"Mismatched repair outcome: {folder}")
            if decision["decision"] in ("no_repair", "escalate"):
                return folder, manifest, diagnosis
            if (decision["decision"] != "repair_once" or attempt == 2
                    or decision.get("next_attempt") != self.attempt_dir(eid, attempt + 1).name):
                raise ValueError(f"Invalid repair chain: {folder}")
        return None

    def dependency_gaps(self, eid, records, allow_warn=False):
        reasons = []
        for dep in self.units[eid]["depends_on"]:
            record = records[dep]
            if record is None:
                reasons.append(dep + ": unfinished")
            elif (record[1]["execution_status"] != "completed"
                  or record[2]["verdict"] not in (("pass", "warn") if allow_warn else ("pass",))
                  or not record[1]["output_artifacts"]
                  or not all(Path(p).exists() for p in record[1]["output_artifacts"])):
                reasons.append(dep + ": inputs not validated/available")
        return reasons

    def snapshot(self):
        # Operation-local: never cache across recording, repairs or deleted outputs.
        return {eid: self.terminal(eid) for eid in self.units}

    def ready(self, allow_warn=False):
        records = self.snapshot()
        ready, waiting = [], []
        for eid, unit in self.units.items():
            if records[eid]:
                continue
            if any(self.attempt_dir(eid, a).exists() for a in range(3)):
                waiting.append({"execution_id": eid, "reason": "resume existing attempt management"})
                continue
            reasons = self.dependency_gaps(eid, records, allow_warn)
            (waiting if reasons else ready).append({"execution_id": eid, "reasons": reasons} if reasons else eid)
        return {"ready": ready, "waiting": waiting}

    def record(self, eid, spec, attempt=0, allow_warn=False):
        if attempt not in (0, 1, 2):
            raise ValueError("Only original, R1 and R2 attempts are allowed")
        folder = self.attempt_dir(eid, attempt)
        if attempt:
            previous = read(self.attempt_dir(eid, attempt - 1) / "repair_decision.json")
            if previous["decision"] != "repair_once":
                raise ValueError("Previous attempt does not authorize repair")
        status, verdict, decision = spec["execution_status"], spec["verdict"], spec["decision"]
        if status not in ("completed", "failed") or verdict not in ("pass", "warn", "fail", "unknown"):
            raise ValueError("Invalid status/verdict")
        if decision not in ("no_repair", "repair_once", "escalate") or (attempt == 2 and decision == "repair_once"):
            raise ValueError("Invalid repair decision")
        if not spec.get("diagnostic_method") or not spec.get("reason"):
            raise ValueError("Explicit diagnostic method and decision reason are required")
        inputs = [str(Path(p).resolve()) for p in spec["input_artifacts"]]
        outputs = [str(Path(p).resolve()) for p in spec["output_artifacts"]]
        if not all(Path(p).is_relative_to(folder) for p in outputs):
            raise ValueError("E outputs must be inside the assigned attempt directory")
        if status == "completed" and (not outputs or not all(Path(p).exists() for p in inputs + outputs)):
            raise ValueError("Completed attempt requires existing inputs and outputs")
        if verdict == "pass" and status != "completed":
            raise ValueError("Failed execution cannot have a passing diagnosis")
        if status == "completed":
            dependencies = {dep: self.terminal(dep) for dep in self.units[eid]["depends_on"]}
            gaps = self.dependency_gaps(eid, dependencies, allow_warn)
            if gaps:
                raise ValueError("Dependency is not accepted/available: " + "; ".join(gaps))
        manifest_path = folder / "execution_manifest.json"
        diagnosis_path = folder / "execution_diagnosis.json"
        manifest = {"schema_version": "1.0", "execution_unit_id": eid,
                    "source_recipe": str(self.recipes[self.units[eid]["consumers"][0]]),
                    "skill_or_script_used": spec["skill_or_script_used"], "command": spec["command"],
                    "input_artifacts": inputs, "output_artifacts": outputs, "execution_status": status}
        diagnosis = {"schema_version": "1.0", "execution_unit_id": eid,
                     "source_execution_plan": str(self.plan), "source_manifest": str(manifest_path),
                     "diagnostic_method": spec["diagnostic_method"],
                     "diagnosis_status": "insufficient_evidence" if verdict == "unknown" else "complete",
                     "verdict": verdict, "findings": spec.get("findings", []),
                     "diagnostic_artifacts": spec.get("diagnostic_artifacts", [])}
        repair = {"execution_unit_id": eid, "source_manifest": str(manifest_path),
                  "source_diagnosis": str(diagnosis_path), "decision": decision, "reason": spec["reason"]}
        if decision == "repair_once":
            repair["next_attempt"] = self.attempt_dir(eid, attempt + 1).name
        records = [(manifest_path, manifest), (diagnosis_path, diagnosis), (folder / "repair_decision.json", repair)]
        if attempt:
            records.append((folder / "repair_outcome.json", {"schema_version": "1.0", "execution_unit_id": eid,
                "attempt_id": folder.name, "source_diagnosis": str(diagnosis_path),
                "status": "resolved" if verdict == "pass" else "unresolved"}))
        # Validate every existing artifact before writing any new one.
        for path, value in records:
            if path.exists() and read(path) != value:
                raise ValueError(f"Finalized artifact differs: {path}")
        for path, value in records:
            immutable(path, value)
        return str(manifest_path)

    def calculation_manifest(self, recipe):
        # Existing long-layout recipes keep their original aggregation location.
        folder = recipe.parent
        if folder.parent.name == "calculations":
            folder = folder / "execution"
        return folder / "execution_manifest.json"

    def aggregate(self):
        terminals = self.snapshot()
        written = []
        for ref, recipe in self.recipes.items():
            ids = [eid for eid, u in self.units.items() if ref in u["consumers"]]
            records = [terminals[eid] for eid in ids]
            if not ids or any(r is None for r in records):
                continue
            sources, inputs, outputs = [], [], []
            for eid, (folder, m, d) in zip(ids, records):
                sources.append({"execution_unit_id": eid, "attempt_id": folder.name,
                                "manifest": str(folder / "execution_manifest.json")})
                inputs.extend(m["input_artifacts"])
                outputs.extend(m["output_artifacts"])
            path = self.calculation_manifest(recipe)
            value = {"schema_version": "1.0", "calculation_id": ref.split("/")[1], "source_recipe": str(recipe),
                     "source_execution_plan": str(self.plan), "execution_sources": sources,
                     "assembly": {"skill_or_script_used": None, "command": None},
                     "input_artifacts": list(dict.fromkeys(inputs)), "output_artifacts": list(dict.fromkeys(outputs)),
                     "execution_status": "completed" if all(r[1]["execution_status"] == "completed" for r in records)
                        and all(Path(p).exists() for p in outputs) else "failed"}
            immutable(path, value)
            written.append(str(path))
        for procedure in self.index["procedures"]:
            pid = procedure["procedure_id"]
            refs = [r for r in self.recipes if r.startswith(pid + "/")]
            procedure_units = [eid for eid, u in self.units.items() if set(u["consumers"]) & set(refs)]
            if any(terminals[eid] is None for eid in procedure_units):
                continue
            paths = [self.calculation_manifest(self.recipes[r]) for r in refs]
            if not refs or not all(p.exists() for p in paths):
                continue
            manifests = list(map(read, paths))
            completed = [r.split("/")[1] for r, m in zip(refs, manifests) if m["execution_status"] == "completed"]
            failed = [r.split("/")[1] for r, m in zip(refs, manifests) if m["execution_status"] != "completed"]
            warnings = [eid for eid in procedure_units if terminals[eid][2]["verdict"] != "pass"]
            gaps = [eid for eid in procedure_units
                    if terminals[eid][1]["execution_status"] != "completed"
                    or terminals[eid][2]["verdict"] in ("fail", "unknown")
                    or not terminals[eid][1]["output_artifacts"]
                    or not all(Path(p).exists() for p in terminals[eid][1]["output_artifacts"])
                    or read(terminals[eid][0] / "repair_decision.json")["decision"] == "escalate"]
            path = self.local(pid) / "procedure_diagnosis.json"
            immutable(path, {"schema_version": "1.0", "procedure_id": pid,
                "sources": {"procedure": str(path.parent / "procedure.json"), "mapping": str(path.parent / "mapping.json"),
                            "calculation_manifests": list(map(str, paths))},
                "verdict": "pass" if not failed and not warnings and not gaps else "warn" if completed else "fail",
                "coverage": {"expected": [r.split("/")[1] for r in refs], "completed": completed, "failed": failed, "missing": []},
                "outputs_for_strategy_diagnosis": list(dict.fromkeys(p for m in manifests for p in m["output_artifacts"] if Path(p).exists())),
                "findings": [{"problem": "Caveated E evidence; not an automatic repair request",
                              "evidence": [str(terminals[eid][0] / "execution_diagnosis.json") for eid in warnings if eid not in gaps]}] if set(warnings) - set(gaps) else [],
                "execution_gaps": [{"problem": "Failed, unavailable or escalated E evidence",
                    "affected_calculations": sorted(set(self.units[eid]["consumers"]) & set(refs)),
                    "evidence": [str(terminals[eid][0] / "execution_diagnosis.json"),
                                 str(terminals[eid][0] / "repair_decision.json")]} for eid in gaps]})
            immutable(path.parent / "repair_decision.json", {"procedure_id": pid, "source_diagnosis": str(path),
                "decision": "escalate" if failed or gaps else "no_repair",
                "reason": "Coverage aggregation; scientific acceptance remains separate.", "targeted_execution_gaps": gaps})
            written.append(str(path))
        return written


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("ready", "record", "aggregate"))
    parser.add_argument("--recipe-root", required=True, type=Path)
    parser.add_argument("--execution-id")
    parser.add_argument("--attempt", type=int, default=0)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--allow-warn", action="store_true")
    args = parser.parse_args()
    execution = Execution(args.recipe_root)
    if args.action == "ready":
        result = execution.ready(args.allow_warn)
    elif args.action == "aggregate":
        result = execution.aggregate()
    else:
        if not args.execution_id or not args.input:
            parser.error("record requires --execution-id and --input")
        payload = json.load(sys.stdin) if str(args.input) == "-" else read(args.input)
        result = execution.record(args.execution_id, payload, args.attempt, args.allow_warn)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
