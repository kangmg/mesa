#!/usr/bin/env python3
"""Map, realize and caption figures in memory; retain one evidence bundle."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if p.name == "SKILL") / "_shared"))
from docx_transaction import load_engine
from mesa_io import write_json_3 as write_json


def prepare(args):
    engines = Path(__file__).resolve().parents[2]
    mapper = load_engine(engines / "map-strategy-figures/scripts/map_strategy_figures.py")
    realizer = load_engine(engines / "realize-strategy-figures/scripts/realize_strategy_figures.py")
    captioner = load_engine(engines / "caption-strategy-figures/scripts/caption_strategy_figures.py")
    mapping = mapper.map_figures(args)
    if mapping is None:
        return None
    root = Path(args.figure_root).resolve() if args.figure_root else Path(args.recipe_root).resolve().parent / f"{mapping['strategy_id']}_figure"
    bundle = root / "figure_bundle.json"
    realization = realizer.realize_figures(mapping, root, Path(args.project_root).resolve(), bundle, args.force, args.include_blocked)
    options = SimpleNamespace(polish=args.polish, no_llm=not args.polish, model=args.model, save_prompt=None, save_response=None)
    captions = captioner.caption_figures(mapping, realization, options, bundle, bundle)
    write_json(bundle, {"schema_version": 1, "kind": "mesa_figure_bundle", "mapping": mapping,
                        "realization": realization, "captions": captions})
    return bundle


def main():
    mapper = load_engine(Path(__file__).resolve().parents[2] / "map-strategy-figures/scripts/map_strategy_figures.py")
    parser = mapper.parser()
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--include-blocked", action="store_true")
    parser.add_argument("--polish", action="store_true")
    args = parser.parse_args()
    if args.outdir:
        parser.error("Use --figure-root for the single figure bundle")
    result = prepare(args)
    if result:
        print(json.dumps({"figure_bundle": str(result)}))


if __name__ == "__main__":
    main()
