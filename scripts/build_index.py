"""Embed standardized whole-place texts with Param 2 and write a versioned, atomically-switched index.

Usage: python scripts/build_index.py [--limit N] [--dry-run]
Checkpointing: every embedded batch is written to the content-addressed cache immediately, so a
crash/rate-limit resumes without re-embedding. The index switch (data/index/CURRENT) happens only
after vectors, ids and manifest are fully written.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.db import connect  # noqa: E402
from backend.app.services.param2 import EmbeddingCache, Param2Client, text_hash  # noqa: E402


def main(limit=None, dry=False, activate=True):
    conn = connect()
    rows = conn.execute("SELECT place_id, embed_text, embed_text_hash FROM places WHERE coverage_tier='rich' "
                        "AND embed_text IS NOT NULL ORDER BY place_id").fetchall()
    if limit:
        rows = rows[:limit]
    texts = [r["embed_text"] for r in rows]
    cache = EmbeddingCache()
    missing = [t for t in texts if cache.get(text_hash(t)) is None]
    chars = sum(len(t) for t in missing)
    print(f"{len(texts)} rich places; {len(missing)} need embedding (~{chars} chars); cached {len(texts) - len(missing)}")
    if dry:
        lens = sorted(len(t) for t in texts)
        if lens:
            print(f"text length chars: min {lens[0]} median {lens[len(lens)//2]} max {lens[-1]}")
        return
    client = Param2Client()
    t0 = time.time()
    vecs = client.embed_documents(texts, purpose="index_documents", cache=cache,
                                  on_batch=lambda d, n: print(f"  embedded {d}/{n}  {time.time() - t0:.0f}s", flush=True))
    version = datetime.now(timezone.utc).strftime("v%Y%m%dT%H%M%SZ")
    vdir = config.INDEX_DIR / version
    vdir.mkdir(parents=True)
    np.save(vdir / "vectors.npy", vecs.astype(np.float32))
    (vdir / "ids.json").write_text(json.dumps([r["place_id"] for r in rows]))
    (vdir / "manifest.json").write_text(json.dumps({
        "index_version": version, "model": config.PARAM2_MODEL_ID, "dim": int(vecs.shape[1]),
        "encoding_mode": "default (no task mode documented by the API)", "aspect": "whole_place",
        "count": len(rows), "text_hashes": [r["embed_text_hash"] for r in rows],
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, indent=1))
    print(f"index {version}: {vecs.shape} in {time.time() - t0:.0f}s")
    if not activate:
        print(f"candidate only: CURRENT unchanged. Evaluate with PATA_INDEX_VERSION={version}")
        return
    tmp = config.INDEX_DIR / "CURRENT.tmp"
    tmp.write_text(version)
    tmp.replace(config.INDEX_DIR / "CURRENT")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-activate", action="store_true", help="build a candidate index without switching CURRENT")
    a = ap.parse_args()
    main(a.limit, a.dry_run, activate=not a.no_activate)
