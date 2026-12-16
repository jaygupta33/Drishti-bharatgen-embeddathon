"""Polite, resumable HTTP for public data sources.

- Every successful response is saved immediately under data/raw/<source>/ (resume = skip cached).
- Sequential requests (bounded concurrency = 1), minimum interval per host.
- Retries with exponential backoff on 429/5xx/network errors; honours Retry-After.
- Permanent errors (4xx other than 429) are recorded in a failed queue and not retried.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402

_client = httpx.Client(timeout=120, headers={"User-Agent": config.USER_AGENT}, follow_redirects=True)
_last_call: dict[str, float] = {}
MIN_INTERVAL = {"query.wikidata.org": 2.0, "overpass-api.de": 5.0, "maps.mail.ru": 2.0}
DEFAULT_INTERVAL = 0.5


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _cache_path(source: str, key: str) -> Path:
    h = hashlib.sha256(key.encode()).hexdigest()[:24]
    p = config.RAW_DIR / source / f"{h}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _record_failure(source: str, key: str, err: str):
    with open(config.RAW_DIR / f"failed_{source}.jsonl", "a") as f:
        f.write(json.dumps({"ts": now_iso(), "key": key[:500], "error": err[:300]}) + "\n")


def fetch_json(source: str, url: str, params: dict | None = None, data: dict | None = None,
               method: str = "GET", max_retries: int = 6, use_cache: bool = True, cache_only: bool = False):
    """Returns (payload, retrieved_at). Raises RuntimeError on permanent failure.
    cache_only=True never touches the network: it raises RuntimeError("not cached") for unseen requests."""
    key = json.dumps({"u": url, "p": params, "d": data}, sort_keys=True, ensure_ascii=False)
    cp = _cache_path(source, key)
    if use_cache and cp.exists():
        rec = json.loads(cp.read_text())
        return rec["payload"], rec["retrieved_at"]
    if cache_only:
        raise RuntimeError("not cached")
    host = urlparse(url).netloc
    delay = 5.0
    for attempt in range(max_retries):
        wait = MIN_INTERVAL.get(host, DEFAULT_INTERVAL) - (time.time() - _last_call.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last_call[host] = time.time()
        try:
            r = _client.request(method, url, params=params, data=data)
        except httpx.HTTPError as e:
            print(f"  [{source}] network error {type(e).__name__}; retry in {delay:.0f}s", flush=True)
            time.sleep(delay); delay = min(delay * 2, 120)
            continue
        if r.status_code == 200:
            try:
                payload = r.json()
            except ValueError:
                _record_failure(source, key, "invalid JSON")
                raise RuntimeError("invalid JSON")
            if isinstance(payload, dict) and payload.get("error", {}).get("code") == "maxlag":
                time.sleep(delay); delay = min(delay * 2, 120)
                continue
            ts = now_iso()
            cp.write_text(json.dumps({"key": key, "retrieved_at": ts, "payload": payload}, ensure_ascii=False))
            return payload, ts
        if r.status_code in (429, 500, 502, 503, 504):
            ra = r.headers.get("Retry-After")
            w = float(ra) if ra and ra.isdigit() else delay
            print(f"  [{source}] HTTP {r.status_code}; waiting {w:.0f}s", flush=True)
            time.sleep(min(w, 300)); delay = min(delay * 2, 120)
            continue
        _record_failure(source, key, f"HTTP {r.status_code}: {r.text[:200]}")
        raise RuntimeError(f"HTTP {r.status_code}")
    _record_failure(source, key, "retries exhausted")
    raise RuntimeError("retries exhausted")


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(path)


def read_jsonl(path: Path):
    if not path.exists():
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]
