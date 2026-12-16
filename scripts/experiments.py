"""Controlled retrieval experiments (development tooling; never used by the product at runtime).

Compares index/text variants and eligibility rules with DIRECT COSINE ONLY (the production ranking),
on one evaluation split at a time (default: dev). Query vectors come from the private evaluation cache,
so re-running costs no model calls unless a variant needs document vectors that are not cached.

Variants
  A  baseline index directory (texts as of the first real build)          --baseline-index
  B  improved standardized text WITHOUT the OpenStreetMap sentence         (ablation_texts 'improved_no_osm')
  C  improved text WITH OpenStreetMap surroundings (current production)    (data/index/CURRENT)
Eligibility rules (D) are masks over C: they never change scores, only which records are searchable.

Outputs Hit@1/5/10, MRR, hub statistics (how often the most frequent records fill top-10 lists)
and the record-kind mix of top-10 results. Writes evaluation/results/experiments_<split>_<stamp>.json.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.services.param2 import EmbeddingCache, Param2Client, text_hash  # noqa: E402

QDIR = ROOT / "evaluation" / "private"


def load_index(vdir: Path):
    return np.load(vdir / "vectors.npy"), json.loads((vdir / "ids.json").read_text())


def query_vectors(queries):
    qc = sqlite3.connect(QDIR / "query_vectors.sqlite")
    out = []
    for q in queries:
        r = qc.execute("SELECT vec FROM emb WHERE h=?", (text_hash("EVALQ\x00" + q["text"]),)).fetchone()
        if r is None:
            raise SystemExit(f"query {q['id']} has no cached vector: run scripts/evaluate.py first")
        out.append(np.frombuffer(r[0], dtype=np.float32))
    return np.stack(out)


def score_run(name, V, ids, mask, Q, queries, kinds, top=10):
    pos = {p: i for i, p in enumerate(ids)}
    S = Q @ V.T
    S[:, ~mask] = -9.0
    ranks, hub, kind_mix, excluded = [], Counter(), Counter(), 0
    id_rank = np.argsort(np.argsort(np.array(ids, dtype=object)))
    for qi, q in enumerate(queries):
        order = np.lexsort((id_rank, -S[qi]))[:50]
        for j in order[:top]:
            hub[ids[j]] += 1
            kind_mix[kinds.get(ids[j], "?")] += 1
        t = set(q.get("target_place_ids") or [])
        if t and not q.get("out_of_corpus"):
            if not any(p in pos and mask[pos[p]] for p in t):
                excluded += 1
            ranks.append(next((k + 1 for k, j in enumerate(order) if ids[j] in t), None))
    n = len(ranks) or 1
    total = sum(kind_mix.values()) or 1
    return {"variant": name, "searchable": int(mask.sum()), "n_in_corpus": len(ranks),
            "hit@1": round(sum(r == 1 for r in ranks) / n, 3),
            "hit@5": round(sum(bool(r) and r <= 5 for r in ranks) / n, 3),
            "hit@10": round(sum(bool(r) and r <= 10 for r in ranks) / n, 3),
            "mrr": round(sum(1 / r for r in ranks if r) / n, 3),
            "targets_made_unsearchable": excluded,
            "max_hub_count": max(hub.values()) if hub else 0, "n_queries": len(queries),
            "top10_share_of_10_most_frequent": round(sum(c for _, c in hub.most_common(10)) / total, 3),
            "top_hubs": hub.most_common(5),
            "top10_kind_mix": {k: round(v / total, 3) for k, v in kind_mix.items()}}


def main(a):
    queries = [json.loads(l) for l in open(a.queries) if l.strip()]
    if queries and "query_id" in queries[0]:  # web-sourced format: text queries only (Twin uses stored vectors)
        from scripts.evaluate import from_web
        cur = (config.INDEX_DIR / "CURRENT").read_text().strip()
        idx = set(json.loads((config.INDEX_DIR / cur / "ids.json").read_text()))
        queries = [from_web(r, idx) for r in queries if r["search_mode"] != "twin"]
    queries = [q for q in queries if q.get("split") == a.split]
    Q = query_vectors(queries)
    db = sqlite3.connect(config.DB_PATH)
    meta = {r[0]: dict(zip(("kind", "cs", "wd", "wp", "len", "name"), r[1:])) for r in db.execute(
        "SELECT place_id, record_kind, coord_source, wikidata_id, wikipedia_title, length(embed_text), name FROM places")}
    kinds = {p: m["kind"] for p, m in meta.items()}
    Vc, ids = load_index(config.INDEX_DIR / (config.INDEX_DIR / "CURRENT").read_text().strip())
    results = []

    # A: baseline index, restricted to ids present in both (common eligible set)
    Va, ids_a = load_index(config.INDEX_DIR / a.baseline_index)
    pa = {p: i for i, p in enumerate(ids_a)}
    common = [p for p in ids if p in pa]
    Va_c = Va[[pa[p] for p in common]]
    Vc_c = Vc[[ids.index(p) for p in common]]
    full = np.ones(len(common), dtype=bool)
    results.append(score_run("A baseline text (common ids)", Va_c, common, full, Q, queries, kinds))

    # B: improved text without OSM sentence (embed missing variant texts once, cached)
    btexts = dict(db.execute("SELECT place_id, text FROM ablation_texts WHERE variant='improved_no_osm'").fetchall())
    need = [p for p in common if p in btexts]
    vecs = Param2Client().embed_documents([btexts[p] for p in need], purpose="evaluation_ablation_documents",
                                          cache=EmbeddingCache()) if need else []
    Vb_c = Vc_c.copy()
    cpos = {p: i for i, p in enumerate(common)}
    for p, v in zip(need, vecs):
        Vb_c[cpos[p]] = v
    # C: improved text WITH the OSM sentence (production until 2026-12-16 16:40 UTC; now an ablation variant)
    ctexts = dict(db.execute("SELECT place_id, text FROM ablation_texts WHERE variant='improved_with_osm'").fetchall())
    needc = [p for p in common if p in ctexts]
    vecc = Param2Client().embed_documents([ctexts[p] for p in needc], purpose="evaluation_ablation_documents",
                                          cache=EmbeddingCache()) if needc else []
    Vcc = Vc_c.copy()
    for p, v in zip(needc, vecc):
        Vcc[cpos[p]] = v
    results.append(score_run("B improved text, no OSM (common ids)", Vb_c, common, full, Q, queries, kinds))
    results.append(score_run("C improved text + OSM (common ids)", Vcc, common, full, Q, queries, kinds))

    # D: eligibility rules over C (production index ids)
    def approx(m):
        return (m["cs"] or "").startswith("approx")
    rules = {
        "D0 current rule (>=160 source chars)": lambda m: True,
        "D1 + drop approximate location without Wikidata identity": lambda m: not (approx(m) and not m["wd"]),
        "D2 + drop no Wikidata/Wikipedia and embedded text < 300 chars": lambda m: not (not m["wd"] and not m["wp"] and (m["len"] or 0) < 300),
        "D3 = D1 and D2": lambda m: not (approx(m) and not m["wd"]) and not (not m["wd"] and not m["wp"] and (m["len"] or 0) < 300),
    }
    for name, f in rules.items():
        mask = np.array([f(meta[p]) for p in ids])
        results.append(score_run(name, Vc, ids, mask, Q, queries, kinds))
    # Kind filter (Discover default candidate): places + towns only, same production text
    mask = np.array([meta[p]["kind"] in ("place", "destination") for p in ids])
    results.append(score_run("K places+towns only (Discover default candidate)", Vc, ids, mask, Q, queries, kinds))
    d3 = rules["D3 = D1 and D2"]
    mask = np.array([meta[p]["kind"] in ("place", "destination") and d3(meta[p]) for p in ids])
    results.append(score_run("KD3 places+towns AND D3", Vc, ids, mask, Q, queries, kinds))

    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "split": a.split,
           "index_version": (config.INDEX_DIR / "CURRENT").read_text().strip(), "baseline_index": a.baseline_index,
           "queries_file": str(a.queries), "note": "Seed = team-written; web = assistant paraphrases of public posts (provisional labels). Direct cosine only. Small n: differences of one query are "
                   "large in percentage terms.", "results": results}
    res_dir = ROOT / "evaluation" / "results"
    res_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (res_dir / f"experiments_{a.split}_{stamp}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for r in results:
        print(f"{r['variant']:62s} n={r['n_in_corpus']:2d} idx={r['searchable']:4d} H1={r['hit@1']:.3f} H5={r['hit@5']:.3f} "
              f"H10={r['hit@10']:.3f} MRR={r['mrr']:.3f} maxhub={r['max_hub_count']:2d} top10docs={r['top10_share_of_10_most_frequent']:.2f} "
              f"lost={r['targets_made_unsearchable']} kinds={r['top10_kind_mix']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--queries", default=str(QDIR / "queries.jsonl"))
    ap.add_argument("--baseline-index", default="v20261216T130941Z")
    main(ap.parse_args())
