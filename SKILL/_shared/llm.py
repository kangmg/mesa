"""Small Responses transport with content-addressed SQLite reuse and usage.

Set MESA_LLM_CACHE to a project-local SQLite path. Cache keys include the
complete payload, so source or model changes cannot reuse stale responses.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path


def parse_response(response):
    text = response.get("output_text")
    if not isinstance(text, str):
        text = "\n".join(c["text"] for item in response.get("output", [])
                         for c in item.get("content", []) if isinstance(c.get("text"), str))
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    result = json.loads(text)
    if not isinstance(result, dict):
        raise ValueError("LLM response must be a JSON object")
    return result


def request_json(prompt, model, validate=None):
    payload = {"model": model, "input": json.dumps(prompt, ensure_ascii=False)}
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    key = hashlib.sha256(encoded).hexdigest()
    connection = None
    cache = os.environ.get("MESA_LLM_CACHE")
    try:
        if cache:
            path = Path(cache)
            path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(path, timeout=30)
            connection.execute("CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, response TEXT, usage TEXT, model TEXT, seconds REAL)")
            row = connection.execute("SELECT response FROM responses WHERE key=?", (key,)).fetchone()
            if row:
                result = json.loads(row[0])
                if validate:
                    validate(result)
                return result
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required for an uncached request")
        request = urllib.request.Request("https://api.openai.com/v1/responses", data=encoded,
            headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"}, method="POST")
        started = time.monotonic()
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=600) as handle:
                    response = json.loads(handle.read().decode())
                break
            except urllib.error.HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise RuntimeError(f"LLM request failed: HTTP {exc.code}") from exc
                time.sleep(2 ** attempt)
        result = parse_response(response)
        if validate:
            validate(result)
        if connection:
            connection.execute("INSERT OR REPLACE INTO responses VALUES (?,?,?,?,?)",
                (key, json.dumps(result), json.dumps(response.get("usage", {})), model, time.monotonic() - started))
            connection.commit()
        return result
    finally:
        if connection:
            connection.close()
