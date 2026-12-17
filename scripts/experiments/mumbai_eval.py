"""Mumbai pilot diagnostic evaluation (evaluation/mumbai/benchmark_v1.jsonl: constructed queries, NOT independent).

For the index selected by PATA_DATA_DIR / PATA_INDEX_VERSION (production configuration: documented query instruction,
product default kinds, direct cosine, stable tie-break) it reports, per query and pooled:
  coverage      target in the dataset / searchable (in the index) / inside the Mumbai scope
  rank_all      rank among all covered regions          rank_mumbai  rank after the Greater Mumbai scope filter
  Hit@1/5/10, MRR (conditional on a searchable target and end-to-end), Recall pool coverage (target in top 200 of
  the scope), latency (Param 2 request for uncached queries; ranking time always)
  python -m scripts.experiments.mumbai_eval <label>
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
from backend.app.services.param2 import EmbeddingCache, Param2Client, text_hash  # noqa: E402
from backend.app.services.retrieval import INDEX, Filters  # noqa: E402
from scripts.evaluate import PRODUCT_DEFAULT_KINDS  # noqa: E402

POOL = 200


def metrics(ranks):
    n = len(ranks)
    if not n:
        return {"n": 0}
    return {"n": n, **{f"hit@{k}": round(sum(1 for r in ranks if r and r <= k) / n, 3) for k in (1, 5, 10, 20)},
            "mrr": round(sum(1 / r for r in ranks if r and r <= 50) / n, 3)}


def main(label):
    INDEX.load()
    INDEX.require()
    ids = INDEX.ids
    db = sqlite3.connect(config.DB_PATH)
    by_qid = {}
    for pid, q in db.execute("SELECT place_id, wikidata_id FROM places WHERE wikidata_id IS NOT NULL"):
        by_qid.setdefault(q, []).append(pid)
    qs = [json.loads(l) for l in open(ROOT / "evaluation/mumbai/benchmark_v1.jsonl")]
    instr = config.PARAM2_QUERY_INSTRUCTION
    cache = EmbeddingCache(ROOT / "evaluation/private/query_vectors.sqlite")
    client = Param2Client(db_path=ROOT / "data" / "pata.sqlite")
    rows, lat_embed, lat_rank = [], [], []
    for q in qs:
        h = text_hash("EVALQ\x00INSTR\x00" + instr + "\x00" + q["text"])
        v = cache.get(h)
        if v is None:
            t0 = time.perf_counter()
            v, _ = client.embed_query_checked(q["text"], purpose="evaluation_query_mumbai", instruction=instr)
            lat_embed.append((time.perf_counter() - t0) * 1000)
            cache.put(h, v)
        targets = {p for qid in q["target_qids"] for p in by_qid.get(qid, [])}
        tj = {INDEX.pos[p] for p in targets if p in INDEX.pos}
        rec = {"id": q["id"], "lang": q["language"], "mode": q["mode"], "in_dataset": bool(targets),
               "searchable": bool(tj), "in_mumbai_scope": bool(tj) and any(INDEX.in_mumbai[j] for j in tj)}
        t0 = time.perf_counter()
        s = INDEX.scores(v)
        for scope in ("all", "mumbai"):
            mask, _ = INDEX.eligible(Filters(kinds=list(PRODUCT_DEFAULT_KINDS), scope=None if scope == "all" else scope))
            order = INDEX.rank(s, mask, POOL)
            rec[f"rank_{scope}"] = next((k + 1 for k, j in enumerate(order) if j in tj), None)
            rec[f"eligible_{scope}"] = int(mask.sum())
        lat_rank.append((time.perf_counter() - t0) * 1000)
        rows.append(rec)
    srch = [r for r in rows if r["searchable"]]
    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "label": label,
           "index_version": INDEX.version, "data_dir": str(config.DATA_DIR), "query_instruction": instr,
           "benchmark": "evaluation/mumbai/benchmark_v1.jsonl (32 constructed diagnostic queries; not independent)",
           "n_queries": len(rows), "coverage": {"in_dataset": sum(r["in_dataset"] for r in rows),
                                                "searchable": len(srch),
                                                "searchable_inside_mumbai_scope": sum(r["in_mumbai_scope"] for r in rows)},
           "eligible_places": {"all": rows[0]["eligible_all"], "mumbai": rows[0]["eligible_mumbai"]},
           "conditional_on_searchable": {"all_regions": metrics([r["rank_all"] for r in srch]),
                                         "mumbai_scope": metrics([r["rank_mumbai"] for r in srch])},
           "end_to_end": {"all_regions": metrics([r["rank_all"] for r in rows]),
                          "mumbai_scope": metrics([r["rank_mumbai"] for r in rows])},
           "recall_pool_coverage_top200_mumbai": round(sum(1 for r in rows if r["rank_mumbai"]) / len(rows), 3),
           "by_language_mumbai_scope_end_to_end": {l: metrics([r["rank_mumbai"] for r in rows if r["lang"] == l])
                                                   for l in sorted({r["lang"] for r in rows})},
           "latency_ms": {"param2_embed_median": round(float(np.median(lat_embed)), 1) if lat_embed else None,
                          "param2_embed_n": len(lat_embed), "rank_both_scopes_median": round(float(np.median(lat_rank)), 2)},
           "rows": rows}
    (ROOT / "evaluation" / "mumbai" / f"results_{label}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps({k: out[k] for k in ("index_version", "coverage", "eligible_places", "conditional_on_searchable",
                                          "end_to_end", "recall_pool_coverage_top200_mumbai", "latency_ms")}, indent=1))
    print("by language:", {l: (m["n"], m["hit@5"], m["mrr"]) for l, m in out["by_language_mumbai_scope_end_to_end"].items()})


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "run")
