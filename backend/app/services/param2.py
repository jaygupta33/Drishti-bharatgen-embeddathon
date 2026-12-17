"""The ONLY model path in Drishti: BharatGen Param 2 Embedding via the official API.

API contract used (verified by a live smoke test on 2026-12-16, not invented):
  POST {PARAM2_API_BASE_URL}/embeddings
  headers: Authorization: Bearer <key>, Content-Type: application/json
  body: {"model": "param2-embedding", "input": str | list[str]}
  response: OpenAI-style {"data": [{"index", "embedding": [2048 floats]}], "usage": {...}}

No query/document task mode is documented, so queries and documents are encoded
identically. There is NO fallback model: if the API is unavailable, callers get
Param2Unavailable and must show an honest unavailable state.
"""
from __future__ import annotations

import hashlib
import math
import sqlite3
import threading
import time
from datetime import datetime, timezone

import httpx
import numpy as np

from .. import config
from ..db import connect


class InputTooLong(Exception):
    """The endpoint reported a token count at its input limit: the text was (or may have been) cut off."""
    def __init__(self, tokens: int, limit: int):
        super().__init__(f"input reached the {limit}-token limit")
        self.tokens, self.limit = tokens, limit


class Param2Unavailable(RuntimeError):
    """Raised when the API key is missing, expired, rate-limited past retries or down."""


def text_hash(text: str) -> str:
    return hashlib.sha256(f"{config.PARAM2_MODEL_ID}\x00{text}".encode()).hexdigest()


class EmbeddingCache:
    """Content-addressed cache for DOCUMENT embeddings only (never user queries)."""

    def __init__(self, path=None):
        self.path = path or (config.CACHE_DIR / "embeddings.sqlite")
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS emb (h TEXT PRIMARY KEY, model TEXT, dim INTEGER, vec BLOB, ts TEXT)"
        )
        self.lock = threading.Lock()

    def get(self, h: str):
        with self.lock:
            row = self.conn.execute("SELECT vec, dim FROM emb WHERE h=?", (h,)).fetchone()
        if not row:
            return None
        return np.frombuffer(row[0], dtype=np.float32).copy()

    def put(self, h: str, vec: np.ndarray):
        with self.lock:
            self.conn.execute(
                "INSERT OR REPLACE INTO emb VALUES (?,?,?,?,?)",
                (h, config.PARAM2_MODEL_ID, int(vec.shape[0]), vec.astype(np.float32).tobytes(),
                 datetime.now(timezone.utc).isoformat()),
            )
            self.conn.commit()


class Param2Client:
    def __init__(self, base_url=None, api_key=None, model=None, timeout=None, db_path=None):
        self.base_url = (base_url or config.PARAM2_API_BASE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else config.PARAM2_API_KEY
        self.model = model or config.PARAM2_MODEL_ID
        self.timeout = timeout or config.PARAM2_TIMEOUT_S
        self._http = httpx.Client(timeout=self.timeout)
        self._db_path = db_path
        self._lock = threading.Lock()
        self.last_status: dict = {"ok": None, "checked_at": None, "error": None}

    @property
    def configured(self) -> bool:
        return bool(self.base_url and self.api_key)

    # ---- audit log: purpose/count/latency/status only, never raw text ----
    def _log(self, purpose, n, tokens, latency_ms, status, error=None):
        try:
            conn = connect(self._db_path) if self._db_path else connect()
            conn.execute(
                "INSERT INTO model_calls (ts, purpose, text_count, prompt_tokens, latency_ms, status, error) VALUES (?,?,?,?,?,?,?)",
                (datetime.now(timezone.utc).isoformat(), purpose, n, tokens, latency_ms, status, (error or "")[:200]),
            )
            conn.commit()
            conn.close()
        except Exception:
            pass
        self.last_status = {"ok": status == "ok", "checked_at": datetime.now(timezone.utc).isoformat(),
                            "error": None if status == "ok" else (error or status)[:200]}

    # Request fields documented on the official model card / launch blog for the Param 2 Embedding server
    # (https://huggingface.co/bharatgenai/Param2-Embedding-1.4B): queries may carry an "instruction";
    # "dimensions" asks for a prefix-truncated, re-normalised vector. Nothing else is ever sent.
    DOCUMENTED_FIELDS = ("instruction", "dimensions")

    def _validate(self, vecs: list[list[float]], expected: int, dim: int | None = None) -> np.ndarray:
        if len(vecs) != expected:
            raise Param2Unavailable(f"API returned {len(vecs)} embeddings for {expected} inputs")
        arr = np.asarray(vecs, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[1] != (dim or config.PARAM2_EXPECTED_DIM):
            raise Param2Unavailable(f"Unexpected embedding shape {arr.shape}")
        if not np.all(np.isfinite(arr)):
            raise Param2Unavailable("Non-finite values in embedding")
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        if np.any(norms == 0):
            raise Param2Unavailable("Zero-norm embedding")
        return arr / norms

    def _embed_batch(self, texts: list[str], purpose: str, max_retries: int = 5, with_usage: bool = False,
                     **fields):
        extra = {k: v for k, v in fields.items() if v is not None}
        if any(k not in self.DOCUMENTED_FIELDS for k in extra):
            raise ValueError(f"undocumented request field(s): {sorted(set(extra) - set(self.DOCUMENTED_FIELDS))}")
        if not self.configured:
            self._log(purpose, len(texts), 0, 0, "unconfigured", "PARAM2_API_KEY or base URL missing")
            raise Param2Unavailable("Param 2 API is not configured (missing key or base URL).")
        delay = 2.0
        last_err = ""
        for attempt in range(max_retries):
            t0 = time.perf_counter()
            try:
                r = self._http.post(
                    f"{self.base_url}/embeddings",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json={"model": self.model, "input": texts, **extra},
                )
            except httpx.HTTPError as e:
                last_err = f"network: {type(e).__name__}"
                self._log(purpose, len(texts), 0, (time.perf_counter() - t0) * 1000, "network_error", last_err)
                time.sleep(delay); delay = min(delay * 2, 60)
                continue
            latency = (time.perf_counter() - t0) * 1000
            if r.status_code == 200:
                body = r.json()
                data = sorted(body.get("data", []), key=lambda d: d.get("index", 0))
                arr = self._validate([d["embedding"] for d in data], len(texts), extra.get("dimensions"))
                tokens = (body.get("usage") or {}).get("prompt_tokens") or 0
                self._log(purpose, len(texts), tokens, latency, "ok")
                return (arr, tokens) if with_usage else arr
            last_err = f"HTTP {r.status_code}: {r.text[:160]}"
            if r.status_code in (401, 403):
                self._log(purpose, len(texts), 0, latency, "auth_error", last_err)
                raise Param2Unavailable("Param 2 API rejected the key (expired or invalid).")
            if r.status_code in (429, 500, 502, 503, 504):
                self._log(purpose, len(texts), 0, latency, f"http_{r.status_code}", last_err)
                ra = r.headers.get("Retry-After")
                wait = float(ra) if ra and ra.replace(".", "", 1).isdigit() else delay
                time.sleep(min(wait, 120)); delay = min(delay * 2, 60)
                continue
            self._log(purpose, len(texts), 0, latency, f"http_{r.status_code}", last_err)
            raise Param2Unavailable(f"Param 2 API error {last_err}")
        raise Param2Unavailable(f"Param 2 API unavailable after {max_retries} attempts ({last_err})")

    def embed_documents(self, texts: list[str], purpose: str = "index_documents",
                        cache: EmbeddingCache | None = None, batch_size: int | None = None,
                        on_batch=None) -> np.ndarray:
        bs = batch_size or config.PARAM2_BATCH_SIZE
        out: list[np.ndarray | None] = [None] * len(texts)
        todo = []
        for i, t in enumerate(texts):
            v = cache.get(text_hash(t)) if cache else None
            if v is not None:
                out[i] = v
            else:
                todo.append(i)
        for s in range(0, len(todo), bs):
            idx = todo[s:s + bs]
            arr = self._embed_batch([texts[i] for i in idx], purpose)
            for j, i in enumerate(idx):
                out[i] = arr[j]
                if cache:
                    cache.put(text_hash(texts[i]), arr[j])
            if on_batch:
                on_batch(s + len(idx), len(todo))
        return np.vstack(out) if out else np.zeros((0, config.PARAM2_EXPECTED_DIM), np.float32)

    def embed_query(self, text: str, purpose: str = "query", instruction: str | None = None) -> np.ndarray:
        """User queries are embedded live and never written to the persistent cache.
        `instruction` is the documented query instruction field (None = production behaviour, no instruction)."""
        with self._lock:
            return self._embed_batch([text], purpose, instruction=instruction)[0]

    def embed_query_checked(self, text: str, purpose: str, instruction: str | None = None,
                            limit: int | None = None) -> tuple[np.ndarray, int]:
        """Like embed_query, but returns the API-reported token count and refuses (InputTooLong) instead of
        silently using a vector of a truncated text: the endpoint caps usage at the limit when it truncates."""
        limit = limit or config.PARAM2_MAX_INPUT_TOKENS
        with self._lock:
            arr, tokens = self._embed_batch([text], purpose, with_usage=True, instruction=instruction)
        if tokens >= limit:
            raise InputTooLong(tokens, limit)
        return arr[0], tokens

    def probe(self, texts: list[str], purpose: str, **fields) -> dict:
        """ONE request, no retries, for experiments: reports status, usage, dims and norms instead of raising,
        so a rejected or ignored parameter is observed rather than retried. Documented fields only."""
        extra = {k: v for k, v in fields.items() if v is not None}
        if any(k not in self.DOCUMENTED_FIELDS for k in extra):
            raise ValueError("undocumented request field")
        t0 = time.perf_counter()
        try:
            r = self._http.post(f"{self.base_url}/embeddings",
                                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                                json={"model": self.model, "input": texts, **extra})
        except httpx.HTTPError as e:
            self._log(purpose, len(texts), 0, (time.perf_counter() - t0) * 1000, "network_error", type(e).__name__)
            return {"status": None, "error": type(e).__name__}
        latency = (time.perf_counter() - t0) * 1000
        out = {"status": r.status_code, "latency_ms": round(latency, 1)}
        if r.status_code != 200:
            out["error"] = r.text[:300]
            self._log(purpose, len(texts), 0, latency, f"http_{r.status_code}", r.text[:160])
            return out
        body = r.json()
        data = sorted(body.get("data", []), key=lambda d: d.get("index", 0))
        vecs = [np.asarray(d["embedding"], dtype=np.float32) for d in data]
        out.update({"usage": body.get("usage"), "model": body.get("model"), "dims": [int(v.shape[0]) for v in vecs],
                    "norms": [round(float(np.linalg.norm(v)), 4) for v in vecs], "vectors": vecs})
        self._log(purpose, len(texts), (body.get("usage") or {}).get("prompt_tokens") or 0, latency, "ok")
        return out


_client: Param2Client | None = None


def get_client() -> Param2Client:
    global _client
    if _client is None:
        _client = Param2Client()
    return _client
