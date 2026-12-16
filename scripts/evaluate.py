"""Evaluation harness. Never fabricates results: every number comes from real retrieval runs.

Input : JSONL of labelled queries (default evaluation/private/queries.jsonl, git-ignored), fields:
  id, text, language, target_place_ids (list; empty for out-of-corpus), out_of_corpus (bool),
  origin ("independent" | "team" | "simulated"), split ("dev" | "test"), consent (bool)
Systems:
  keyword   : evaluation-only deterministic token-overlap baseline (never used in the product)
  param2    : direct Param 2 cosine on the production (enriched) index
  param2_orig (--ablation): direct Param 2 cosine on source-only texts for the SAME places
  refine_sim (--refine-sim): SIMULATED truthful strict answers from the target's stored attributes
Calibration (--calibrate): picks the no-match threshold on the DEV split only, then reports
  false acceptance / false rejection on TEST with that frozen threshold.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.db import connect  # noqa: E402
from backend.app.services import refinement  # noqa: E402
from backend.app.services.param2 import EmbeddingCache, Param2Client  # noqa: E402
from backend.app.services.places import attributes_all  # noqa: E402
from backend.app.services.retrieval import INDEX, Filters  # noqa: E402

TOK = re.compile(r"\w+", re.U)
STOP = set("the a an of in and to is was it at on for with near by from i we there that this which very some".split())


PRODUCT_DEFAULT_KINDS = ("place", "destination")  # frontend FilterBar default "Places and towns"


def toks(s):
    s = unicodedata.normalize("NFC", s.lower())
    return [t for t in TOK.findall(s) if t not in STOP and len(t) > 1]


def keyword_scores(query, ids, docs_tok, idf):
    q = set(toks(query))
    return np.array([sum(idf.get(t, 0) for t in q & d) for d in docs_tok], dtype=float)


def metrics(ranks):
    n = len(ranks)
    if n == 0:
        return {"n": 0}
    return {"n": n,
            "hit@1": round(sum(r == 1 for r in ranks) / n, 3),
            "hit@5": round(sum(r is not None and r <= 5 for r in ranks) / n, 3),
            "hit@10": round(sum(r is not None and r <= 10 for r in ranks) / n, 3),
            "hit@20": round(sum(r is not None and r <= 20 for r in ranks) / n, 3),
            "mrr": round(sum(1 / r if r else 0 for r in ranks) / n, 3)}


def rank_of(order_ids, targets):
    for i, pid in enumerate(order_ids, 1):
        if pid in targets:
            return i
    return None


def from_web(r, indexed):
    """Map a web-sourced record (evaluation/web_sourced/queries_web_v1.jsonl) to the harness format.
    A query counts as in-corpus only if at least one acceptable id is searchable in the CURRENT index;
    otherwise it is a no-match case (absent, browse-only, out of coverage, or no valid answer)."""
    acc = [p for p in r.get("acceptable_place_ids") or [] if p in indexed]
    st = r.get("expected_index_status", "")
    ooc = (not acc) or st.startswith(("out_of_coverage", "no_valid_answer"))
    filt = None
    if r["search_mode"] in ("discover", "twin"):
        state = (r.get("geographical_constraints") or {}).get("state")
        if state:
            filt = {"states": [state]}
    ref = next((p for p in r.get("reference_place_ids") or [] if p in indexed), None)
    return {"id": r["query_id"], "text": r["query_text"], "language": r["original_language"],
            "mode": r["search_mode"], "target_place_ids": [] if ooc else acc, "out_of_corpus": ooc,
            "origin": r.get("query_origin", "web_sourced"), "split": r["split"], "filters": filt,
            "reference_id": ref, "status": st, "consent": True}


def main(a):
    qs = [json.loads(l) for l in open(a.queries) if l.strip()]
    qs = [q for q in qs if q.get("consent", True)]
    INDEX.load()
    INDEX.require()
    ids = INDEX.ids
    if qs and "query_id" in qs[0]:
        idx_set = set(ids)
        qs = [from_web(r, idx_set) for r in qs]
        if a.mode:
            qs = [q for q in qs if q["mode"] in a.mode.split(",")]
    conn = connect()
    texts = {r[0]: r[1] for r in conn.execute("SELECT place_id, embed_text FROM places WHERE embed_text IS NOT NULL")}
    names = {r[0]: r[1] for r in conn.execute("SELECT place_id, name FROM places")}
    docs_tok = [set(toks(texts.get(i, ""))) for i in ids]
    df = Counter(t for d in docs_tok for t in d)
    idf = {t: math.log((len(ids) + 1) / (c + 0.5)) for t, c in df.items()}
    client = Param2Client()
    qcache_dir = ROOT / "evaluation" / "private"
    qcache_dir.mkdir(parents=True, exist_ok=True)
    qcache = EmbeddingCache(qcache_dir / "query_vectors.sqlite")

    orig_vecs = None
    if a.ablation:
        rows = conn.execute("SELECT place_id, text FROM ablation_texts WHERE variant='original_sources_only'").fetchall()
        tmap = {r[0]: r[1] for r in rows}
        missing = [i for i in ids if i not in tmap]
        if missing:
            print(f"ablation: {len(missing)} places lack a source-only text; using production text for them")
        abl_texts = [tmap.get(i, texts[i]) for i in ids]
        orig_vecs = client.embed_documents(abl_texts, purpose="evaluation_ablation_documents", cache=EmbeddingCache())

    per = []
    latencies = []
    for q in qs:
        from backend.app.services.param2 import text_hash
        instr = None if a.no_instruction else config.PARAM2_QUERY_INSTRUCTION
        h = text_hash("EVALQ\x00" + q["text"]) if not instr else text_hash("EVALQ\x00INSTR\x00" + instr + "\x00" + q["text"])
        v = qcache.get(h)
        if q.get("mode") == "twin":
            if not q.get("reference_id"):
                per.append({"id": q["id"], "mode": "twin", "skipped": "reference place not searchable", "split": q["split"],
                            "language": q["language"], "origin": q.get("origin"), "out_of_corpus": True, "targets": []})
                continue
            v = INDEX.vector_of(q["reference_id"])  # Twin compares the stored reference vector (no model call)
            q = {**q, "filters": {**(q.get("filters") or {}), "exclude_ids": [q["reference_id"]]}}
        if v is None:
            t0 = time.perf_counter()
            v = client.embed_query(q["text"], purpose="evaluation_query", instruction=instr)
            latencies.append((time.perf_counter() - t0) * 1000)
            qcache.put(h, v)
        fd = dict(q.get("filters") or {})
        if not a.no_product_defaults:
            fd.setdefault("kinds", list(PRODUCT_DEFAULT_KINDS))  # what every UI mode sends unless the user changes it
        filt = Filters(**fd)
        mask, _ = INDEX.eligible(filt)
        s = INDEX.scores(v)
        order_full = [ids[i] for i in INDEX.rank(s, mask, 200)]
        order = order_full[:50]
        ks = keyword_scores(q["text"], ids, docs_tok, idf)
        korder = [ids[i] for i in INDEX.rank(ks, mask & (ks > 0), 50)]
        targets = set(q.get("target_place_ids") or [])
        rec = {"id": q["id"], "mode": q.get("mode", "recall"), "status": q.get("status"), "language": q["language"], "origin": q.get("origin", "team"), "split": q.get("split", "test"),
               "out_of_corpus": bool(q.get("out_of_corpus")), "targets": sorted(targets),
               "top_score": float(s[INDEX.pos[order[0]]]) if order else None,
               "rank_param2": rank_of(order, targets), "rank_keyword": rank_of(korder, targets),
               "top5_param2": [(p, names.get(p), round(float(s[INDEX.pos[p]]), 4)) for p in order[:5]],
               "top10_param2": [(p, names.get(p)) for p in order[:10]],
               "top5_keyword": [(p, names.get(p)) for p in korder[:5]]}
        if orig_vecs is not None:
            so = orig_vecs @ v
            rec["rank_param2_orig"] = rank_of([ids[i] for i in INDEX.rank(so, mask, 50)], targets)
        if a.refine_sim and targets:
            rec["rank_in_200"] = rank_of(order_full, targets)
            tgt = next((t for t in targets if t in set(order_full)), next(iter(targets)))
            attrs_t = attributes_all().get(tgt, {})
            sim_answers = []
            for key in ("worship", "fort", "lake", "river", "waterfall", "sea", "hills", "forest", "cave", "museum"):
                if attrs_t.get(key, {}).get("value") is not None:
                    sim_answers.append({"key": key, "answer": "yes" if attrs_t[key]["value"] else "no", "strict": True})
                if len(sim_answers) >= 3:
                    break
            rec["pools"] = {}
            for P in (50, 100, 200):
                kept_p, _ = refinement.apply(order_full[:P], sim_answers)
                rec["pools"][P] = {"in_pool": rank_of(order_full[:P], targets) is not None,
                                   "rank_after": rank_of(kept_p, targets), "pool_after": len(kept_p)}
        if a.refine_sim and targets and rec["rank_param2"]:
            tgt = next(iter(targets))
            pool = order[:50]
            answers = []
            attrs = attributes_all().get(tgt, {})
            for key in ("worship", "fort", "lake", "river", "waterfall", "sea", "hills", "forest", "cave", "museum"):
                if attrs.get(key, {}).get("value") is not None:
                    answers.append({"key": key, "answer": "yes" if attrs[key]["value"] else "no", "strict": True})
                if len(answers) >= 3:
                    break
            kept, removed = refinement.apply(pool, answers)
            rec["refine_sim"] = {"answers": [x["key"] for x in answers], "pool_before": len(pool), "pool_after": len(kept),
                                 "rank_before": rec["rank_param2"], "rank_after": rank_of(kept, targets)}
        per.append(rec)

    skipped = [r for r in per if r.get("skipped")]
    per = [r for r in per if not r.get("skipped")]
    inc = [r for r in per if not r["out_of_corpus"] and r["targets"]]
    ooc = [r for r in per if r["out_of_corpus"]]
    report = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "index_version": INDEX.version,
              "indexed_places": len(ids), "queries_total": len(per), "in_corpus": len(inc), "out_of_corpus": len(ooc),
              "query_origins": dict(Counter(r["origin"] for r in per)),
              "note": "Team-written or simulated queries are NOT independent user observations; see per-origin breakdown.",
              "query_instruction": None if a.no_instruction else config.PARAM2_QUERY_INSTRUCTION,
              "filters": "raw (no product defaults)" if a.no_product_defaults else
                         f"product defaults: kinds={list(PRODUCT_DEFAULT_KINDS)} plus each record's own constraints",
              "overall": {}, "by_language": {}, "by_origin": {}}
    systems = ["param2", "keyword"] + (["param2_orig"] if a.ablation else [])
    for sname in systems:
        report["overall"][sname] = metrics([r.get(f"rank_{sname}") for r in inc])
    for lang in sorted({r["language"] for r in inc}):
        report["by_language"][lang] = {s: metrics([r.get(f"rank_{s}") for r in inc if r["language"] == lang]) for s in systems}
    report["by_split"] = {sp: {s: metrics([r.get(f"rank_{s}") for r in inc if r["split"] == sp]) for s in systems}
                          for sp in sorted({r["split"] for r in inc})}
    report["by_mode"] = {m: {s: metrics([r.get(f"rank_{s}") for r in inc if r["mode"] == m]) for s in systems}
                         for m in sorted({r["mode"] for r in inc})}
    report["by_mode_split"] = {f"{m}/{sp}": metrics([r.get("rank_param2") for r in inc if r["mode"] == m and r["split"] == sp])
                               for m in sorted({r["mode"] for r in inc}) for sp in sorted({r["split"] for r in inc})}
    report["skipped"] = [{"id": r["id"], "reason": r["skipped"]} for r in skipped]
    report["no_match_cases"] = dict(Counter(r.get("status") or "out_of_corpus" for r in ooc))
    for o in sorted({r["origin"] for r in inc}):
        report["by_origin"][o] = {s: metrics([r.get(f"rank_{s}") for r in inc if r["origin"] == o]) for s in systems}
    # ---- coverage vs conditional accuracy (web-sourced format only) ----
    # "answerable": the query has a real answer inside the covered states (absent, browse-only or searchable),
    # i.e. excludes out-of-coverage and no-valid-answer records. Conditional accuracy = metrics over answerable
    # records whose target is searchable now; end-to-end = hits / all answerable (a missing place counts as a miss).
    ans = [r for r in per if r.get("status") and not str(r["status"]).startswith(("out_of_coverage", "no_valid_answer"))]
    if ans:
        def _cov(rows):
            srch = [r for r in rows if r["targets"] and not r["out_of_corpus"]]
            e2e = metrics([r.get("rank_param2") if (r["targets"] and not r["out_of_corpus"]) else None for r in rows])
            return {"answerable": len(rows), "target_searchable": len(srch),
                    "coverage": round(len(srch) / len(rows), 3) if rows else None,
                    "conditional_on_searchable": metrics([r.get("rank_param2") for r in srch]),
                    "end_to_end": e2e}
        report["coverage_aware"] = {
            "definition": "answerable = target exists inside the covered states (searchable, browse-only or absent from the "
                          "dataset); end_to_end counts non-searchable targets as misses",
            "all": _cov(ans),
            "by_mode": {m: _cov([r for r in ans if r["mode"] == m]) for m in sorted({r["mode"] for r in ans})},
            "by_split": {sp: _cov([r for r in ans if r["split"] == sp]) for sp in sorted({r["split"] for r in ans})},
            "by_mode_split": {f"{m}/{sp}": _cov([r for r in ans if r["mode"] == m and r["split"] == sp])
                              for m in sorted({r["mode"] for r in ans}) for sp in sorted({r["split"] for r in ans})}}
    if latencies:
        report["param2_query_latency_ms"] = {"n": len(latencies), "median": round(statistics.median(latencies)),
                                             "p95": round(sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)])}
    if a.refine_sim:
        ps = [r for r in inc if r.get("pools") and r["mode"] == "recall"]
        if ps:
            report["recall_pool_experiment"] = {
                "label": "SIMULATED truthful strict answers (up to 3 verified facts of the target); Recall queries only",
                "n": len(ps), **{str(P): {
                    "target_in_pool": round(sum(r["pools"][P]["in_pool"] for r in ps) / len(ps), 3),
                    "hit@1_after": round(sum(r["pools"][P]["rank_after"] == 1 for r in ps) / len(ps), 3),
                    "hit@5_after": round(sum((r["pools"][P]["rank_after"] or 99) <= 5 for r in ps) / len(ps), 3),
                    "median_pool_after": statistics.median(r["pools"][P]["pool_after"] for r in ps)} for P in (50, 100, 200)}}
        rs = [r["refine_sim"] for r in inc if r.get("refine_sim")]
        if rs:
            report["refinement_simulated"] = {
                "label": "SIMULATED answers taken from the target's own stored attributes (sanity check, not user sessions)",
                "n": len(rs), "median_pool_before": statistics.median(x["pool_before"] for x in rs),
                "median_pool_after": statistics.median(x["pool_after"] for x in rs),
                "hit@1_before": round(sum(x["rank_before"] == 1 for x in rs) / len(rs), 3),
                "hit@1_after": round(sum(x["rank_after"] == 1 for x in rs) / len(rs), 3),
                "target_lost": sum(x["rank_after"] is None for x in rs)}
    # ---- no-match calibration: dev only, frozen threshold evaluated on test ----
    # Twin scores are reference-to-place similarities, not query-to-place: never mixed into calibration.
    inc = [r for r in inc if r["mode"] != "twin"] if a.calibrate else inc
    ooc = [r for r in ooc if r["mode"] != "twin"] if a.calibrate else ooc
    dev_in = [r["top_score"] for r in inc if r["split"] == "dev" and r["rank_param2"] == 1]
    dev_out = [r["top_score"] for r in ooc if r["split"] == "dev"]
    if a.calibrate:
        if len(dev_in) < 5 or len(dev_out) < 5:
            report["calibration"] = {"status": "insufficient dev data", "dev_in_correct": len(dev_in), "dev_out": len(dev_out)}
        else:
            cands = sorted(set(dev_in + dev_out))
            best = max(cands, key=lambda t: (np.mean([x >= t for x in dev_in]) + np.mean([x < t for x in dev_out])) / 2)
            cal = {"no_match_threshold": round(float(best), 4), "strong_threshold": None,
                   "method": "maximise balanced accuracy on dev split (in-corpus correct top-1 vs out-of-corpus)",
                   "dev_n_in": len(dev_in), "dev_n_out": len(dev_out), "index_version": INDEX.version,
                   "dev_scores_in_correct": sorted(round(x, 4) for x in dev_in),
                   "dev_scores_out": sorted(round(x, 4) for x in dev_out),
                   "created_at": report["created_at"]}
            for sp in ("validation", "test"):
                s_in = [r for r in inc if r["split"] == sp]
                s_out = [r for r in ooc if r["split"] == sp]
                cal[sp] = {"n_in": len(s_in), "n_out": len(s_out),
                           "false_rejection_rate": round(float(np.mean([r["top_score"] < best for r in s_in])), 3) if s_in else None,
                           "false_acceptance_rate": round(float(np.mean([r["top_score"] >= best for r in s_out])), 3) if s_out else None,
                           "accepted": sum(r["top_score"] >= best for r in s_in + s_out),
                           "rejected": sum(r["top_score"] < best for r in s_in + s_out),
                           "ambiguous_within_0.01": sum(abs(r["top_score"] - best) < 0.01 for r in s_in + s_out)}
            cal["reliable"] = bool(cal.get("test", {}).get("false_acceptance_rate") is not None
                                   and cal["test"]["false_acceptance_rate"] <= 0.2
                                   and (cal["test"]["false_rejection_rate"] or 0) <= 0.3)
            report["calibration"] = cal
            if a.write_calibration:
                (config.INDEX_DIR / "calibration.json").write_text(json.dumps(cal, indent=1))
    out_dir = ROOT / "evaluation" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"_{Path(a.queries).stem}_{INDEX.version}"
    (out_dir / f"report_{stamp}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    priv = qcache_dir / f"per_query_{stamp}.json"  # may contain query text-derived info: keep private
    priv.write_text(json.dumps(per, indent=1, ensure_ascii=False))
    print(json.dumps(report, indent=1, ensure_ascii=False))
    print(f"\nreport -> {out_dir / f'report_{stamp}.json'}\nper-query (private) -> {priv}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", default=str(ROOT / "evaluation" / "private" / "queries.jsonl"))
    ap.add_argument("--ablation", action="store_true")
    ap.add_argument("--refine-sim", action="store_true")
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--write-calibration", action="store_true")
    ap.add_argument("--no-product-defaults", action="store_true",
                    help="do not apply the UI's default Kind filter (places + towns); reproduces reports made before 16 Dec 23:30 IST")
    ap.add_argument("--no-instruction", action="store_true", help="embed queries without the documented instruction (pre-17 Dec behaviour)")
    ap.add_argument("--mode", default="", help="comma list of modes to keep (web-sourced format only)")
    main(ap.parse_args())
