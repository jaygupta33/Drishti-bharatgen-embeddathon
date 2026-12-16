"""In-memory Recall sessions. Stores only the query VECTOR and structured filters, never raw text.
Sessions expire after 30 minutes and are lost on restart (by design)."""
from __future__ import annotations

import secrets
import threading
import time

import numpy as np

TTL_S = 1800
_store: dict[str, dict] = {}
_lock = threading.Lock()


def create(qvec: np.ndarray, meta: dict) -> str:
    sid = secrets.token_urlsafe(16)
    with _lock:
        _gc()
        _store[sid] = {"qvec": qvec, "meta": meta, "t": time.time()}
    return sid


def get(sid: str) -> dict | None:
    with _lock:
        s = _store.get(sid)
        if s and time.time() - s["t"] < TTL_S:
            s["t"] = time.time()
            return s
        _store.pop(sid, None)
        return None


def delete(sid: str):
    with _lock:
        _store.pop(sid, None)


def _gc():
    now = time.time()
    for k in [k for k, v in _store.items() if now - v["t"] > TTL_S]:
        del _store[k]
