"""Priority 6: embedding dimension ablation from cached full-size vectors (NO model calls).

Documented method (model card): keep the first N values of the 2048-d vector and re-normalise; applied to BOTH
query and document vectors. Verified on the competition endpoint: the server's `dimensions=1024` output equals this
prefix truncation exactly (docs/evidence/param2/endpoint_probe.json).

Production state: production index + production query encoding (documented query instruction), product default
filters, direct cosine, stable id tie-break. Dev and held-out splits are reported separately.
  PATA_DATA_DIR=data/baseline_env PATA_INDEX_VERSION=v20261216T164408Z .venv/bin/python -m scripts.experiments.dimension_ablation
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.services.param2 import text_hash  # noqa: E402
from backend.app.services.retrieval import INDEX, Filters  # noqa: E402
from scripts.evaluate import PRODUCT_DEFAULT_KINDS  # noqa: E402
from scripts.experiments.instruction_eval import load_queries  # noqa: E402

DIMS = (2048, 1024, 512, 256)
QDIR = ROOT / "evaluation" / "private"


def metrics(ranks):
    n = len(ranks)
    if not n:
        return {"n": 0}
    return {"n": n, **{f"hit@{k}": round(sum(bool(r) and r <= k for r in ranks) / n, 3) for k in (1, 5, 10, 20)},
            "mrr": round(sum(1 / r for r in ranks if r and r <= 50) / n, 3)}


def trunc(M, d):
    X = M[..., :d].astype(np.float32)
    return X / np.linalg.norm(X, axis=-1, keepdims=True)


def main():
    INDEX.load()
    INDEX.require()
    ids = INDEX.ids
    V = INDEX.vecs
    instr = config.PARAM2_QUERY_INSTRUCTION
    qc = sqlite3.connect(QDIR / "query_vectors.sqlite")
    rows = []
    for q in load_queries(set(ids)):
        t = set(q.get("target_place_ids") or [])
        if not t or q.get("out_of_corpus"):
            continue
        key = text_hash("EVALQ\x00INSTR\x00" + instr + "\x00" + q["text"]) if instr else text_hash("EVALQ\x00" + q["text"])
        r = qc.execute("SELECT vec FROM emb WHERE h=?", (key,)).fetchone()
        if r is None:
            continue  # never embedded: this experiment makes no API calls
        fd = dict(q.get("filters") or {})
        fd.setdefault("kinds", list(PRODUCT_DEFAULT_KINDS))
        mask, _ = INDEX.eligible(Filters(**fd))
        rows.append((q, np.frombuffer(r[0], dtype=np.float32), mask, t))
    id_rank = np.argsort(np.argsort(np.array(ids, dtype=object)))
    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "index_version": INDEX.version,
           "query_instruction": instr, "n_queries": len(rows), "model_calls": 0,
           "method": "prefix truncation to N dims + L2 re-normalisation of query and document vectors", "dims": {}}
    for d in DIMS:
        Vd = trunc(V, d)
        res = []
        for q, v, mask, t in rows:
            s = Vd @ trunc(v, d)
            s[~mask] = -9.0
            order = np.lexsort((id_rank, -s))[:50]
            res.append({"set": q["set"], "split": q.get("split"), "lang": q["language"],
                        "rank": next((k + 1 for k, j in enumerate(order) if ids[j] in t), None)})
        qs = np.stack([trunc(v, d) for _, v, _, _ in rows])
        t0 = time.perf_counter()
        for _ in range(20):
            Vd @ qs.T
        lat = (time.perf_counter() - t0) / (20 * len(rows)) * 1000
        D = out["dims"][str(d)] = {"index_bytes_float32": int(Vd.nbytes), "matmul_ms_per_query": round(lat, 4)}
        for grp in ("dev", "heldout"):
            sel = [r for r in res if (r["split"] == "dev") == (grp == "dev")]
            D[grp] = {"all": metrics([r["rank"] for r in sel]),
                      "seed": metrics([r["rank"] for r in sel if r["set"] == "seed"]),
                      "web": metrics([r["rank"] for r in sel if r["set"] == "web"]),
                      "by_language": {l: metrics([r["rank"] for r in sel if r["lang"] == l]) for l in sorted({r["lang"] for r in sel})}}
    full = out["dims"]["2048"]
    out["decision"] = ("keep 2048 (production default): smaller sizes are reported for reference; the index has "
                       f"{len(ids)} vectors ({full['index_bytes_float32'] / 1e6:.1f} MB), so memory and latency are not constraints")
    (ROOT / "docs/evidence" / "dimension_ablation.json").write_text(json.dumps(out, indent=1))
    for d in DIMS:
        D = out["dims"][str(d)]
        print(f"{d:5d}  {D['index_bytes_float32'] / 1e6:6.1f} MB  {D['matmul_ms_per_query']:.3f} ms/q | dev {D['dev']['all']} | heldout {D['heldout']['all']}")


if __name__ == "__main__":
    main()
