"""Priority 1b: query instruction experiment (documented Param 2 Embedding query instruction).

  A  production: query embedded with NO instruction (existing behaviour)
  B  query embedded with instruction="Retrieve text based on user query." (documented server field)
Documents are unchanged in both arms (production index, no instruction), so no re-indexing is involved.
Ranking: product default filters + record constraints -> direct cosine -> stable id tie-break (production).

Decision rule (frozen before held-out data is embedded): adopt B only if, on the DEV splits (seed dev + web dev,
pooled), MRR improves AND Hit@5 does not drop. Only after that decision are validation/test queries embedded
with the instruction (--heldout).

Run against the exact production state:
  PATA_DATA_DIR=data/baseline_env PATA_INDEX_VERSION=v20261216T164408Z .venv/bin/python -m scripts.experiments.instruction_eval
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app.services.param2 import EmbeddingCache, Param2Client, text_hash  # noqa: E402
from backend.app.services.retrieval import INDEX, Filters  # noqa: E402
from scripts.evaluate import PRODUCT_DEFAULT_KINDS, from_web  # noqa: E402

INSTR = "Retrieve text based on user query."
QDIR = ROOT / "evaluation" / "private"


def load_queries(idx):
    seed = [dict(json.loads(l), set="seed") for l in open(QDIR / "queries.jsonl") if l.strip()]
    web = [dict(from_web(json.loads(l), idx), set="web") for l in open(ROOT / "evaluation/web_sourced/queries_web_v1.jsonl")
           if l.strip()]
    return [q for q in seed + web if q.get("mode", "recall") != "twin"]


def metrics(ranks):
    n = len(ranks)
    if not n:
        return {"n": 0}
    return {"n": n, **{f"hit@{k}": round(sum(bool(r) and r <= k for r in ranks) / n, 3) for k in (1, 5, 10, 20)},
            "mrr": round(sum(1 / r for r in ranks if r and r <= 50) / n, 3)}


def main(a):
    INDEX.load()
    INDEX.require()
    ids = INDEX.ids
    splits = ("validation", "test") if a.heldout else ("dev",)
    qs = [q for q in load_queries(set(ids)) if q.get("split", "test") in splits]
    plain_cache = EmbeddingCache(QDIR / "query_vectors.sqlite")
    client = Param2Client(db_path=ROOT / "data" / "pata.sqlite")  # audit log always in the main DB
    lat = {"plain": [], "instruction": []}
    rows = []
    determinism = []
    for q in qs:
        hp = text_hash("EVALQ\x00" + q["text"])
        hi = text_hash("EVALQ\x00INSTR\x00" + INSTR + "\x00" + q["text"])
        vp = plain_cache.get(hp)
        if vp is None:
            t0 = time.perf_counter(); vp = client.embed_query(q["text"], purpose="evaluation_query")
            lat["plain"].append((time.perf_counter() - t0) * 1000); plain_cache.put(hp, vp)
        elif a.measure_latency and len(lat["plain"]) < 20:  # re-embed a few plain queries: latency + determinism check
            t0 = time.perf_counter(); v2 = client.embed_query(q["text"], purpose="experiment_instruction_latency")
            lat["plain"].append((time.perf_counter() - t0) * 1000); determinism.append(float(v2 @ vp))
        vi = plain_cache.get(hi)
        if vi is None:
            t0 = time.perf_counter(); vi = client.embed_query(q["text"], purpose="experiment_query_instruction", instruction=INSTR)
            lat["instruction"].append((time.perf_counter() - t0) * 1000); plain_cache.put(hi, vi)
        fd = dict(q.get("filters") or {})
        fd.setdefault("kinds", list(PRODUCT_DEFAULT_KINDS))
        mask, _ = INDEX.eligible(Filters(**fd))
        t = set(q.get("target_place_ids") or [])
        rec = {"id": q["id"], "set": q["set"], "split": q.get("split"), "lang": q["language"], "mode": q.get("mode", "recall"),
               "in_corpus": bool(t) and not q.get("out_of_corpus"), "cos_plain_instr": round(float(vp @ vi), 4)}
        for arm, v in (("A", vp), ("B", vi)):
            s = INDEX.scores(v)
            order = [ids[i] for i in INDEX.rank(s, mask, 50)]
            rec[f"rank_{arm}"] = next((k + 1 for k, p in enumerate(order) if p in t), None) if rec["in_corpus"] else None
            rec[f"top10_{arm}"] = order[:10]
            rec[f"top1score_{arm}"] = round(float(s[INDEX.pos[order[0]]]), 4) if order else None
        rows.append(rec)
    inc = [r for r in rows if r["in_corpus"]]
    res = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "index_version": INDEX.version,
           "splits": splits, "instruction": INSTR, "documents": "production index, no instruction",
           "filters": f"product default kinds {list(PRODUCT_DEFAULT_KINDS)} + record constraints",
           "decision_rule": "adopt B iff pooled DEV MRR improves and pooled DEV Hit@5 does not drop",
           "n_queries": len(rows), "n_in_corpus": len(inc), "arms": {}}
    for arm in ("A", "B"):
        R = res["arms"][arm] = {"pooled": metrics([r[f"rank_{arm}"] for r in inc])}
        for st in ("seed", "web"):
            R[st] = metrics([r[f"rank_{arm}"] for r in inc if r["set"] == st])
        R["by_language"] = {l: metrics([r[f"rank_{arm}"] for r in inc if r["lang"] == l]) for l in sorted({r["lang"] for r in inc})}
        R["by_mode"] = {m: metrics([r[f"rank_{arm}"] for r in inc if r["mode"] == m]) for m in sorted({r["mode"] for r in inc})}
        hub = Counter(p for r in rows for p in r[f"top10_{arm}"])
        tot = sum(hub.values()) or 1
        R["hubs"] = {"max_top10_count": max(hub.values()) if hub else 0, "distinct_docs_in_top10s": len(hub),
                     "share_of_top10_slots_by_10_most_frequent": round(sum(c for _, c in hub.most_common(10)) / tot, 3),
                     "most_frequent": [(p, c) for p, c in hub.most_common(5)]}
        R["mean_top1_score"] = round(statistics.mean([r[f"top1score_{arm}"] for r in rows if r[f"top1score_{arm}"] is not None] or [0]), 4)
    res["cos_plain_vs_instruction_query"] = {"median": statistics.median(r["cos_plain_instr"] for r in rows),
                                             "min": min(r["cos_plain_instr"] for r in rows)}
    res["latency_ms"] = {k: ({"n": len(v), "median": round(statistics.median(v)), "max": round(max(v))} if v else None)
                         for k, v in lat.items()}
    if determinism:
        res["plain_requery_cosine_vs_cached"] = {"n": len(determinism), "min": round(min(determinism), 6)}
    pA, pB = res["arms"]["A"]["pooled"], res["arms"]["B"]["pooled"]
    if not a.heldout:
        res["decision"] = "adopt instruction" if (pB["mrr"] > pA["mrr"] and pB["hit@5"] >= pA["hit@5"]) else "keep production (no instruction)"
    res["per_query_changes"] = sorted(((r["id"], r["lang"], r["rank_A"], r["rank_B"]) for r in inc if r["rank_A"] != r["rank_B"]),
                                      key=lambda x: x[0])
    tag = "heldout" if a.heldout else "dev"
    out = ROOT / "docs/evidence" / "param2" / f"instruction_experiment_{tag}.json"
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in res.items() if k != "per_query_changes"}, indent=1, ensure_ascii=False))
    print("changed ranks (id, lang, A, B):", res["per_query_changes"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--heldout", action="store_true", help="validation+test, only after the dev decision is frozen")
    ap.add_argument("--measure-latency", action="store_true")
    main(ap.parse_args())
