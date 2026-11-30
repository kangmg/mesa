"""Reaction-neutral energy inputs, evidence labels and correction CLI.

Reaction equations, reference cycles and ranking rules stay in their engines.
"""
import argparse
import csv
import json
import math
import sys
from collections.abc import Mapping
from pathlib import Path

KB_EV_PER_K = 8.617333262145e-5


class EnergyRecords:
    def __init__(self, error=ValueError):
        self.error = error

    def number(self, value, label):
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise self.error(f"{label} must be numeric") from exc
        if not math.isfinite(number):
            raise self.error(f"{label} must be finite")
        return number

    def choose(self, override, configured, default):
        if override is not None:
            return self.number(override, "override")
        return self.number(configured, "configured value") if configured is not None else float(default)

    def resolve(self, record, label):
        corrections = record.get("corrections_ev", {})
        if corrections is None:
            corrections = {}
        if not isinstance(corrections, Mapping):
            raise self.error(f"{label}.corrections_ev must be an object")
        if "free_energy_ev" in record:
            if "electronic_energy_ev" in record or corrections:
                raise self.error(f"{label} supplies free_energy_ev together with electronic_energy_ev/corrections_ev; this risks double counting")
            total = self.number(record["free_energy_ev"], f"{label}.free_energy_ev")
            return {"total_eV": total, "electronic_energy_eV": None, "components_eV": {"provided_free_energy": total}}
        if "electronic_energy_ev" not in record:
            raise self.error(f"{label} requires free_energy_ev or electronic_energy_ev")
        electronic = self.number(record["electronic_energy_ev"], f"{label}.electronic_energy_ev")
        components = {"electronic": electronic}
        components.update({str(k): self.number(v, f"{label}.corrections_ev.{k}") for k, v in corrections.items()})
        return {"total_eV": sum(components.values()), "electronic_energy_eV": electronic, "components_eV": components}

    def require(self, refs, species):
        for name in species:
            if name not in refs:
                raise self.error(f"Missing required reference species: {name}")

    def normalize(self, payload, required, optional=(), *, compositions=False, policy_fallback=None):
        if not isinstance(payload, Mapping):
            raise self.error("Input must be an object")
        if "free_energy_records" in payload:
            rows = payload["free_energy_records"]
            if not isinstance(rows, list):
                raise self.error("free_energy_records must be a list")
            refs, grouped = {}, {}
            composition_map = payload.get("state_compositions", {}) if compositions else {}
            if composition_map is None:
                composition_map = {}
            if not isinstance(composition_map, Mapping):
                raise self.error("state_compositions must be an object")
            kinds = ("gas", "liquid", "reference", "aqueous") if compositions else ("gas", "liquid", "reference")
            for record in rows:
                if not isinstance(record, Mapping):
                    raise self.error("Every free_energy_records entry must be an object")
                kind = str(record.get("kind", ""))
                if kind in kinds:
                    species = str(record.get("species") or record.get("id") or "")
                    if species in (*required, *optional):
                        refs[species] = dict(record)
                elif kind == "surface":
                    motif, state = str(record.get("motif") or ""), str(record.get("state") or "")
                    if motif and state:
                        cooked = dict(record)
                        if "composition" not in cooked and state in composition_map:
                            cooked["composition"] = composition_map[state]
                        entry = grouped.setdefault(motif, {"motif": motif, "motif_class": record.get("motif_class", "unspecified"), "states": {}})
                        entry["states"][state] = cooked
            motifs = list(grouped.values())
        else:
            if "motifs" not in payload or "references" not in payload:
                raise self.error("Input must contain either free_energy_records or motifs+references")
            refs = dict(payload["references"])
            motifs = payload["motifs"]
            if not isinstance(motifs, list) or not motifs:
                raise self.error("motifs must be a non-empty list")
            if any(not isinstance(m, Mapping) or "motif" not in m or "states" not in m for m in motifs):
                raise self.error("Each motif must contain motif and states")
            motifs = [{"motif": str(m["motif"]), "motif_class": m.get("motif_class", "unspecified"), "states": dict(m["states"])} for m in motifs]
        self.require(refs, required)
        return {"conditions": dict(payload.get("conditions", {})),
                "reference_policy": dict(payload.get("reference_policy", payload.get(policy_fallback, {}))),
                "references": refs, "motifs": motifs}


def aggregate_evidence_state(records):
    records = records.values() if isinstance(records, Mapping) else records
    values = [str(r.get("evidence_acceptance_state", "unknown")) for r in records]
    if any(v in ("failed", "excluded") for v in values):
        return "failed"
    if "accepted-with-caveat" in values:
        return "accepted-with-caveat"
    return "accepted" if values and all(v == "accepted" for v in values) else "unknown"


def aggregate_caveats(records):
    records = records.values() if isinstance(records, Mapping) else records
    return list(dict.fromkeys(str(c) for r in records for c in (r.get("evidence_caveats") or [])))


def has_provenance(value):
    if isinstance(value, str):
        return bool(value.strip())
    return isinstance(value, Mapping) and any(str(v).strip() for v in value.values())


def add_warning(warnings, code, severity, message):
    warnings.append({"code": code, "severity": severity, "message": message})


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(row.get(key), ensure_ascii=False, sort_keys=True)
                             if isinstance(row.get(key), (list, dict)) else row.get(key) for key in fields})


def parse_correction_args(mode):
    parser = argparse.ArgumentParser(description=f"Compute {mode.upper()} free-energy bookkeeping.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--outdir", required=True, type=Path)
    parser.add_argument("--export-tables", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--reference-electrode", choices=("RHE", "SHE"))
    keys = ["temperature_K", "pH", "potential_v", "h2o_reference_correction_eV", "closure_tolerance_eV"]
    keys += ["o2_cycle_free_energy_eV"] if mode == "oer" else ["hno3_molecular_correction_eV", "nh3_molecular_correction_eV"]
    for key in keys:
        parser.add_argument("--" + key.lower().replace("_", "-"), type=float, dest=key.lower())
    args = parser.parse_args()
    args.overrides = {key: getattr(args, key.lower()) for key in keys}
    args.overrides["reference_electrode"] = args.reference_electrode
    return args


def correction_main(mode, engine):
    args = engine["parse_args"]()
    try:
        payload = json.loads(args.input.expanduser().read_text(encoding="utf-8"))
        result = engine["compute_bookkeeping"](payload, overrides=args.overrides)
    except (ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    args.outdir.mkdir(parents=True, exist_ok=True)
    engine["write_outputs"](args.outdir, result, export_tables=args.export_tables)
    if mode == "oer":
        summary = {"motif_count": len(result["descriptors"]), "best_motif": result["activity_ranking"][0]["motif"] if result["activity_ranking"] else None}
    else:
        summary = {"motif_pathway_count": len(result["pathway_descriptors"]), "best_entry": result["pathway_ranking"][0]["entry_id"] if result["pathway_ranking"] else None}
    print(json.dumps(dict(summary, warning_count=len(result["warnings"]), outputs=str(args.outdir)), indent=2))
    return 3 if args.strict and (result["summary"]["closure_failure_count"] or result["summary"]["blocking_warning_count"]) else 0
