"""Controlled text-representation experiment: same records, same filters, same ranking (Param 2 + direct cosine +
stable id tie-break); only the embedded TEXT changes.

  B          production text of the current index (vectors as served)
  E_native   B + Hindi / state-language Wikipedia lead (original language)
  F_sections B + English Wikipedia sections describing the place
  G_both     B + both

Records whose variant text equals B keep their production vector, so differences come only from changed texts.
Filters: the product defaults (Kind = places + towns) plus each record's own constraints (state for Discover/Twin).
Twin queries use the reference place's vector FROM THE SAME VARIANT (no model call for queries).

Decisions are made on DEV splits only (seed dev + web dev). Validation/test are printed with --report-all and are
reported after a decision is frozen.

  .venv/bin/python -m scripts.text_experiments --dry-run          # counts and token estimate, no model calls
  .venv/bin/python -m scripts.text_experiments                     # dev splits
  .venv/bin/python -m scripts.text_experiments --report-all        # all splits (after the decision)
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.services.param2 import EmbeddingCache, Param2Client, text_hash  # noqa: E402
from scripts.evaluate import PRODUCT_DEFAULT_KINDS, from_web  # noqa: E402

VARIANTS = ("E_native", "F_sections", "G_both")
QDIR = ROOT / "evaluation" / "private"


def load_queries(idx_ids: set[str]):
    seed = [dict(json.loads(l), set="seed") for l in open(QDIR / "queries.jsonl") if l.strip()]
    web = [dict(from_web(json.loads(l), idx_ids), set="web")
           for l in open(ROOT / "evaluation/web_sourced/queries_web_v1.jsonl") if l.strip()]
    return seed + web


def qvec(qc, text):
    instr = config.PARAM2_QUERY_INSTRUCTION  # same query encoding as production
    key = text_hash("EVALQ\x00INSTR\x00" + instr + "\x00" + text) if instr else text_hash("EVALQ\x00" + text)
    r = qc.execute("SELECT vec FROM emb WHERE h=?", (key,)).fetchone()
    return None if r is None else np.frombuffer(r[0], dtype=np.float32)


def run(V, ids, meta, queries, qc):
    pos = {p: i for i, p in enumerate(ids)}
    id_rank = np.argsort(np.argsort(np.array(ids, dtype=object)))
    kinds_ok = np.array([meta[p]["kind"] in PRODUCT_DEFAULT_KINDS for p in ids])
    out = []
    for q in queries:
        t = set(q.get("target_place_ids") or [])
        if not t or q.get("out_of_corpus"):
            continue
        mask = kinds_ok.copy()
        st = (q.get("filters") or {}).get("states")
        if st:
            mask &= np.array([meta[p]["state"] in st for p in ids])
        if q.get("mode") == "twin":
            if q.get("reference_id") not in pos:
                continue
            v = V[pos[q["reference_id"]]]
            mask[pos[q["reference_id"]]] = False
        else:
            v = qvec(qc, q["text"])
            if v is None:
                continue
        s = V @ v
        s[~mask] = -9.0
        order = np.lexsort((id_rank, -s))[:200]
        rank = next((k + 1 for k, j in enumerate(order) if ids[j] in t and mask[j]), None)
        out.append({"id": q["id"], "set": q["set"], "split": q.get("split"), "mode": q.get("mode", "recall"), "rank": rank})
    return out


def metrics(rows):
    n = len(rows)
    if not n:
        return {"n": 0}
    rk = [r["rank"] for r in rows]
    return {"n": n, **{f"hit@{k}": round(sum(bool(x) and x <= k for x in rk) / n, 3) for k in (1, 5, 10, 20)},
            "mrr": round(sum(1 / x for x in rk if x and x <= 50) / n, 3)}


def main(a):
    cur = os.getenv("PATA_INDEX_VERSION") or (config.INDEX_DIR / "CURRENT").read_text().strip()
    V0 = np.load(config.INDEX_DIR / cur / "vectors.npy")
    ids = json.loads((config.INDEX_DIR / cur / "ids.json").read_text())
    db = sqlite3.connect(config.DB_PATH)
    meta = {r[0]: {"kind": r[1], "state": r[2]} for r in db.execute("SELECT place_id, record_kind, state FROM places")}
    vt = {}
    for vn in VARIANTS:
        vt[vn] = dict(db.execute("SELECT place_id, text FROM ablation_texts WHERE variant=?", (vn,)).fetchall())
    cache = EmbeddingCache()
    model = config.PARAM2_MODEL_ID
    plan = {}
    for vn in VARIANTS:
        need = [p for p in ids if p in vt[vn]]
        uncached = [p for p in need if cache.get(text_hash(vt[vn][p])) is None]
        plan[vn] = {"changed_records": len(need), "uncached": len(uncached),
                    "est_tokens_uncached": int(sum(len(vt[vn][p]) for p in uncached) / 3.7)}
    print(json.dumps({"index": cur, "records": len(ids), "plan": plan}, indent=1))
    if a.dry_run:
        return
    client = Param2Client()
    mats = {"B": V0}
    for vn in VARIANTS:
        if a.variants and vn not in a.variants.split(","):
            continue
        need = [p for p in ids if p in vt[vn]]
        vecs = client.embed_documents([vt[vn][p] for p in need], purpose="evaluation_ablation_documents", cache=cache) if need else []
        M = V0.copy()
        pos = {p: i for i, p in enumerate(ids)}
        for p, v in zip(need, vecs):
            M[pos[p]] = v
        mats[vn] = M
    qc = sqlite3.connect(QDIR / "query_vectors.sqlite")
    queries = load_queries(set(ids))
    splits = ("dev", "validation", "test") if a.report_all else ("dev",)
    res = {}
    for vn, M in mats.items():
        rows = run(M, ids, meta, queries, qc)
        res[vn] = {}
        for sset in ("seed", "web"):
            for sp in splits:
                sel = [r for r in rows if r["set"] == sset and r["split"] == sp]
                res[vn][f"{sset}/{sp}"] = metrics(sel)
                if sset == "web":
                    for m in ("recall", "discover", "twin"):
                        res[vn][f"web/{sp}/{m}"] = metrics([r for r in sel if r["mode"] == m])
        res[vn]["_per_query"] = {r["id"]: r["rank"] for r in rows if r["split"] in splits}
    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "index_version": cur,
           "splits_reported": splits, "filters": f"product default kinds {list(PRODUCT_DEFAULT_KINDS)} + record constraints",
           "ranking": "Param 2 vectors, direct cosine, stable id tie-break (production)", "plan": plan,
           "results": {vn: {k: v for k, v in r.items() if k != "_per_query"} for vn, r in res.items()}}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    tag = "all" if a.report_all else "dev"
    (ROOT / "evaluation/results" / f"text_experiments_{tag}_{stamp}.json").write_text(json.dumps(out, indent=1))
    (QDIR / f"text_experiments_per_query_{tag}_{stamp}.json").write_text(json.dumps({vn: r["_per_query"] for vn, r in res.items()}, indent=1))
    for vn, r in res.items():
        for k, m in r.items():
            if k.startswith("_") or not m.get("n"):
                continue
            print(f"{vn:11s} {k:24s} n={m['n']:2d} H1={m['hit@1']:.3f} H5={m['hit@5']:.3f} H10={m['hit@10']:.3f} "
                  f"H20={m['hit@20']:.3f} MRR={m['mrr']:.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report-all", action="store_true")
    ap.add_argument("--variants", default="")
    main(ap.parse_args())
