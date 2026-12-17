"""Param 2 Embedding vs non-model retrieval baselines, on identical conditions (NO new model calls).

Held constant across methods: the live index's places (same ids), the same evaluation queries (seed + web-sourced,
Discover and Recall; Twin is reported separately), the same user-confirmed filters + product default kinds (the same
eligibility mask), the same stable id tie-break and the same metrics (rank within top 50).

Methods (only the scoring changes):
  param2      Param 2 Embedding: cosine(query vector with the documented instruction, place vector)   <- Drishti
  bm25        Okapi BM25 (k1=1.5, b=0.75) over word tokens of the embedded place text + ALL names/aliases
  tfidf       TF-IDF keyword overlap (the evaluate.py keyword baseline), same text
  char3       character-trigram TF-IDF cosine ("fuzzy" matching), same text
  regex_name  regex/dictionary matching: a place scores if its name or any alias (any language, >= 4 chars) occurs
              in the query as a whole phrase (2 points), or its town/destination name does (1 point)
  random      expected value of a random ordering of the eligible places (exact, analytic)
Lexical methods get all multilingual aliases (more than Param 2's document text contains) to give them their best
chance. No method is combined with another (Drishti's ranking is Param 2 only).

Output: evaluation/baseline_comparison.json
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.services.param2 import text_hash  # noqa: E402
from backend.app.services.retrieval import INDEX, Filters  # noqa: E402
from scripts.evaluate import PRODUCT_DEFAULT_KINDS, toks  # noqa: E402
from scripts.experiments.instruction_eval import load_queries  # noqa: E402

CUT = 50
METHODS = ("param2", "bm25", "tfidf", "char3", "regex_name", "random")


def norm(s):
    return unicodedata.normalize("NFC", s.lower())


def trigrams(s):
    s = " " + re.sub(r"\s+", " ", norm(s)) + " "
    return Counter(s[i:i + 3] for i in range(len(s) - 2))


def metrics(ranks):
    n = len(ranks)
    if not n:
        return {"n": 0}
    return {"n": n, **{f"hit@{k}": round(sum(1 for r in ranks if r and r <= k) / n, 3) for k in (1, 5, 10, 20)},
            "mrr": round(sum(1 / r for r in ranks if r and r <= CUT) / n, 3)}


def random_expect(N, t):
    """Exact expectations for a random order of N eligible places with t targets among them."""
    if N <= 0 or t <= 0:
        return {k: 0.0 for k in ("hit@1", "hit@5", "hit@10", "hit@20", "rr")}
    def p_none(k):
        p = 1.0
        for i in range(min(k, N)):
            p *= max(0, N - t - i) / (N - i)
        return p
    rr = sum((p_none(r - 1) - p_none(r)) / r for r in range(1, min(CUT, N) + 1))
    return {"hit@1": 1 - p_none(1), "hit@5": 1 - p_none(5), "hit@10": 1 - p_none(10), "hit@20": 1 - p_none(20), "rr": rr}


def main():
    INDEX.load()
    INDEX.require()
    ids = INDEX.ids
    n_docs = len(ids)
    id_rank = np.argsort(np.argsort(np.array(ids, dtype=object)))
    db = sqlite3.connect(config.DB_PATH)
    meta = {r[0]: r[1:] for r in db.execute("SELECT place_id, embed_text, name, destination FROM places")}
    aliases = defaultdict(set)
    for pid, t in db.execute("SELECT place_id, text FROM aliases"):
        aliases[pid].add(t)
    # ---- lexical document representations (embedded text + every name/alias) ----
    full = [(meta[i][0] or "") + " " + (meta[i][1] or "") + " " + " ".join(aliases[i]) for i in ids]
    dtoks = [toks(t) for t in full]
    dl = np.array([len(d) for d in dtoks], float)
    avgdl = dl.mean()
    tf = [Counter(d) for d in dtoks]
    df = Counter(t for d in tf for t in d)
    idf_bm25 = {t: math.log(1 + (n_docs - c + 0.5) / (c + 0.5)) for t, c in df.items()}
    idf_kw = {t: math.log((n_docs + 1) / (c + 0.5)) for t, c in df.items()}
    dsets = [set(d) for d in tf]
    inv = defaultdict(list)
    for j, d in enumerate(tf):
        for t, c in d.items():
            inv[t].append((j, c))
    tri = [trigrams(t) for t in full]
    tdf = Counter(g for d in tri for g in d)
    tidf = {g: math.log((n_docs + 1) / (c + 0.5)) for g, c in tdf.items()}
    tinv = defaultdict(list)
    for j, d in enumerate(tri):
        w = {g: (1 + math.log(c)) * tidf[g] for g, c in d.items()}
        nrm = math.sqrt(sum(x * x for x in w.values())) or 1
        for g, x in w.items():
            tinv[g].append((j, x / nrm))
    name_ix = defaultdict(set)   # normalised phrase -> doc indices (own name/alias)
    dest_ix = defaultdict(set)   # normalised town/destination -> doc indices
    for j, i in enumerate(ids):
        for a in {meta[i][1] or ""} | aliases[i]:
            a = re.sub(r"\s+", " ", norm(a)).strip()
            if len(a) >= 4:
                name_ix[a].add(j)
        d = norm(meta[i][2] or "").strip()
        if len(d) >= 4:
            dest_ix[d].add(j)
    maxw = max(len(k.split()) for k in list(name_ix) + list(dest_ix))

    def s_bm25(q):
        s = np.zeros(n_docs)
        for t in set(toks(q)):
            for j, c in inv.get(t, ()):
                s[j] += idf_bm25[t] * c * 2.5 / (c + 1.5 * (0.25 + 0.75 * dl[j] / avgdl))
        return s

    def s_tfidf(q):
        qs = set(toks(q))
        s = np.zeros(n_docs)
        for t in qs:
            for j, _ in inv.get(t, ()):
                s[j] += idf_kw[t]
        return s

    def s_char3(q):
        qg = trigrams(q)
        w = {g: (1 + math.log(c)) * tidf.get(g, 0) for g, c in qg.items()}
        nrm = math.sqrt(sum(x * x for x in w.values())) or 1
        s = np.zeros(n_docs)
        for g, x in w.items():
            for j, y in tinv.get(g, ()):
                s[j] += x / nrm * y
        return s

    def s_regex(q):
        words = re.findall(r"\w+", norm(q))
        s = np.zeros(n_docs)
        seen = set()
        for n in range(1, maxw + 1):
            for k in range(len(words) - n + 1):
                ph = " ".join(words[k:k + n])
                if ph in seen:
                    continue
                seen.add(ph)
                for j in name_ix.get(ph, ()):
                    s[j] += 2
                for j in dest_ix.get(ph, ()):
                    s[j] += 1
        return s

    instr = config.PARAM2_QUERY_INSTRUCTION
    qc = sqlite3.connect(ROOT / "evaluation/private/query_vectors.sqlite")
    rows = []
    for q in load_queries(set(ids)):
        t = {p for p in (q.get("target_place_ids") or []) if p in INDEX.pos}
        if not t or q.get("out_of_corpus") or q.get("mode") == "twin":
            continue
        r = qc.execute("SELECT vec FROM emb WHERE h=?", (text_hash("EVALQ\x00INSTR\x00" + instr + "\x00" + q["text"]),)).fetchone()
        if r is None:
            continue  # not embedded before: this comparison makes no model calls
        fd = dict(q.get("filters") or {})
        fd.setdefault("kinds", list(PRODUCT_DEFAULT_KINDS))
        mask, _ = INDEX.eligible(Filters(**fd))
        tj = {INDEX.pos[p] for p in t}
        rec = {"id": q["id"], "set": q["set"], "split": q.get("split"), "lang": q["language"], "mode": q.get("mode", "recall"),
               "eligible": int(mask.sum()), "targets_eligible": len(tj & set(np.where(mask)[0]))}
        scores = {"param2": INDEX.vecs @ np.frombuffer(r[0], dtype=np.float32), "bm25": s_bm25(q["text"]),
                  "tfidf": s_tfidf(q["text"]), "char3": s_char3(q["text"]), "regex_name": s_regex(q["text"])}
        for m, s in scores.items():
            s = s.astype(float).copy()
            s[~mask] = -1e9
            if m != "param2":
                s[(s <= 0) & mask] = -1e8  # no lexical evidence at all = not retrieved (ranked after every match)
            order = np.lexsort((id_rank, -s))[:CUT]
            rk = next((k + 1 for k, j in enumerate(order) if j in tj and s[j] > -1e8), None)
            rec[m] = rk
        rec["random"] = random_expect(rec["eligible"], rec["targets_eligible"])
        rows.append(rec)

    def summarize(sel):
        out = {}
        for m in METHODS[:-1]:
            out[m] = metrics([r[m] for r in sel])
        n = len(sel)
        if n:
            out["random"] = {"n": n, **{k: round(sum(r["random"][k] for r in sel) / n, 3) for k in ("hit@1", "hit@5", "hit@10", "hit@20")},
                             "mrr": round(sum(r["random"]["rr"] for r in sel) / n, 3)}
        return out

    groups = {"all": rows,
              "dev": [r for r in rows if r["split"] == "dev"],
              "heldout": [r for r in rows if r["split"] != "dev"]}
    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "index_version": INDEX.version,
           "n_places": n_docs, "query_instruction": instr, "model_calls": 0, "design": __doc__,
           "results": {g: summarize(v) for g, v in groups.items()},
           "by_set": {s: summarize([r for r in rows if r["set"] == s]) for s in ("seed", "web")},
           "by_mode": {m: summarize([r for r in rows if r["mode"] == m]) for m in ("recall", "discover")},
           "by_language": {l: summarize([r for r in rows if r["lang"] == l]) for l in sorted({r["lang"] for r in rows})},
           "head_to_head_vs_param2": {m: {"param2_better": sum(1 for r in rows if (r["param2"] or 99) < (r[m] or 99)),
                                          "tie": sum(1 for r in rows if (r["param2"] or 99) == (r[m] or 99)),
                                          "baseline_better": sum(1 for r in rows if (r[m] or 99) < (r["param2"] or 99))}
                                      for m in METHODS[1:-1]},
           "rows": [{k: v for k, v in r.items() if k != "random"} for r in rows]}
    (ROOT / "evaluation" / "baseline_comparison.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for g in ("all", "dev", "heldout"):
        print(f"== {g}")
        for m, v in out["results"][g].items():
            print(f"  {m:11s} n={v['n']:3d} H1={v['hit@1']:.3f} H5={v['hit@5']:.3f} H10={v['hit@10']:.3f} H20={v['hit@20']:.3f} MRR={v['mrr']:.3f}")
    print("by language MRR:", {l: {m: v[m]["mrr"] for m in ("param2", "bm25", "regex_name")} for l, v in out["by_language"].items()})
    print("head to head:", out["head_to_head_vs_param2"])


if __name__ == "__main__":
    main()
