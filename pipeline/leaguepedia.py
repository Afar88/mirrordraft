"""Leaguepedia cargo API client with on-disk caching and rate-limit respect.

Leaguepedia (lol.fandom.com) exposes a free MediaWiki cargo API. No key needed,
but be polite: one request per ~2 seconds, cache everything.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://lol.fandom.com/api.php"
UA = "mirrordraft/0.1 (self-scouting research; contact via github)"
CACHE = Path(__file__).resolve().parent.parent / "data" / "cargo-cache"
MIN_INTERVAL = 4.0

_last_call = 0.0


def _cache_key(params: dict) -> Path:
    raw = urllib.parse.urlencode(sorted(params.items()))
    import hashlib
    return CACHE / (hashlib.sha1(raw.encode()).hexdigest() + ".json")


def cargo(tables: str, fields: str, where: str = "", limit: int = 500,
          order: str = "", offset: int = 0, join_on: str = "") -> list[dict]:
    """One cargo query, cached forever on disk. Returns list of row dicts."""
    global _last_call
    params = {"action": "cargoquery", "format": "json", "tables": tables,
              "fields": fields, "limit": str(limit), "offset": str(offset)}
    if where:
        params["where"] = where
    if order:
        params["order_by"] = order
    if join_on:
        params["join_on"] = join_on
    key = _cache_key(params)
    if key.exists():
        return json.loads(key.read_text())
    wait = MIN_INTERVAL - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    url = API + "?" + urllib.parse.urlencode(params)
    payload = None
    for attempt in range(5):
        wait = MIN_INTERVAL - (time.time() - _last_call)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        _last_call = time.time()
        with urllib.request.urlopen(req, timeout=40) as resp:
            payload = json.load(resp)
        err = payload.get("error", {})
        if err.get("code") == "ratelimited":
            backoff = 20 * (attempt + 1)
            print(f"ratelimited, backing off {backoff}s")
            time.sleep(backoff)
            continue
        if err:
            raise RuntimeError(f"cargo error: {err.get('code')} {err.get('info','')[:120]}")
        break
    if payload is None or "error" in (payload or {}):
        raise RuntimeError("cargo failed after retries (ratelimited)")
    rows = [r["title"] for r in (payload or {}).get("cargoquery", [])]
    key.parent.mkdir(parents=True, exist_ok=True)
    key.write_text(json.dumps(rows))
    return rows


def cargo_all(tables: str, fields: str, where: str = "", order: str = "",
              join_on: str = "", page: int = 500) -> list[dict]:
    """Paginate a cargo query to completion (cargo caps at 500/page)."""
    out: list[dict] = []
    offset = 0
    while True:
        rows = cargo(tables, fields, where=where, limit=page, order=order,
                     offset=offset, join_on=join_on)
        out.extend(rows)
        if len(rows) < page:
            return out
        offset += page
