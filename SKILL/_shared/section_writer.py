"""Shared section-writer execution; prompts and scientific validators stay local."""
import os
import hashlib
import json
from pathlib import Path


def run_sections(args, engine, kind):
    """Use the calling engine's functions, including injected test transports."""
    digest_path = Path(args.digest)
    digest = engine["read_json"](digest_path)
    outdir = Path(args.outdir) if args.outdir else engine["default_outdir"](digest_path)
    debug = getattr(args, "debug", False)
    manuscript = Path(args.manuscript_docx) if getattr(args, "manuscript_docx", "") else None
    if kind == "methods":
        context = engine["load_formalism_guide"](args.formalism_guide)
    else:
        context = engine["extract_docx_context"](manuscript)
        if debug:
            engine["write_json"](outdir / "manuscript_context.json", context)
    prompt = engine["build_prompt"](digest, context)
    if debug:
        engine["write_text"](outdir / "llm_prompt.txt", prompt)
    source, missing = "deterministic", ["LLM was not used; deterministic smoke-test prose was generated."]
    filename = f"{kind}_section_text"
    request_key = None
    inputs = (digest_path, digest) if kind == "methods" else (digest_path, manuscript, digest, context)
    if args.no_llm:
        sections = engine["deterministic_sections"](digest)
    else:
        request = engine["build_payload"](args.model, prompt)
        request_key = hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        parsed = None
        saved = outdir / f"{filename}.json"
        if saved.is_file() and not getattr(args, "refresh", False):
            try:
                cached = engine["read_json"](saved)
                if cached.get("request_sha256") == request_key and cached.get("validation", {}).get("ok"):
                    normalized = engine["normalize_sections"](cached)
                    checked = engine["assemble_output"](*inputs, normalized, cached.get("missing_details", []), "llm")
                    if checked["validation"]["ok"]:
                        parsed = cached
            except (ValueError, KeyError, TypeError):
                pass  # Invalid cache entries never bypass the current validator.
        if parsed is None:
            engine["load_default_env"]()
            key = os.environ.get("OPENAI_API_KEY")
            if not key:
                raise SystemExit("OPENAI_API_KEY is not set. Export it or add it to DEPENDENCY/.env, or use --no-llm.")
            response = engine["call_openai"](request, key)
            if debug:
                engine["write_json"](outdir / "llm_response.json", response)
            parsed = engine["parse_json_text"](engine["output_text"](response))
        sections = engine["normalize_sections"](parsed)
        missing = parsed.get("missing_details", [])
        missing = [str(x) for x in missing] if isinstance(missing, list) else []
        source = "llm"
    payload = engine["assemble_output"](*inputs, sections, missing, source)
    if request_key and payload["validation"]["ok"]:
        payload["request_sha256"] = request_key
    if kind != "methods":
        payload["manuscript_context_path"] = str(outdir / "manuscript_context.json") if debug else None
    engine["write_json"](outdir / f"{filename}.json", payload)
    if source == "llm" and not payload["validation"]["ok"]:
        raise SystemExit(f"LLM output failed validation. See {filename}.json.")
    return payload
