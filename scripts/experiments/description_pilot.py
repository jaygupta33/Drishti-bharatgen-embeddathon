"""Priority 4: place-description length pilot (+ native-language lead variant), DEV queries only.

Pilot set (fixed before any variant is scored): the searchable targets of DEV queries (seed dev + web dev, non-Twin)
plus their strongest competitors, i.e. the documents ranked above them by the current index with production query
encoding, taken round-robin until PILOT_SIZE. Targets and competitors get the same treatment, so a longer text cannot
win simply because only the target changed. All other documents keep their production vectors.

Texts are built deterministically from verified, licensed source material only, in a fixed field order:
  1 head ("Name. Category in Town, State, India.")      2 Wikivoyage listing / lead / Understand (as stored)
  3 English Wikipedia lead (full)                        4 English Wikipedia sections: descriptive headings first
     (architecture, description, geography, ...), then history, then any other section except references etc.
  5 "Also known as: ..." (Wikidata labels/aliases, any language)
and cut at a sentence boundary under the token cap (chars / 3.36, measured English chars per API token). Nothing is
invented or padded: places with little material simply stay short, and actual lengths are reported.
  L128, L512, L1024, L1800 : the same ordered material cut at each cap (English only)
  E_native                 : production text + Hindi / state-language Wikipedia lead (original language)

Output: docs/evidence/description_length_ablation.json
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "ingest"))
from backend.app import config  # noqa: E402
from backend.app.services.param2 import EmbeddingCache, Param2Client, text_hash  # noqa: E402
from scripts.evaluate import PRODUCT_DEFAULT_KINDS  # noqa: E402
from scripts.experiments.instruction_eval import load_queries  # noqa: E402

PILOT_SIZE = 60
HELDOUT = "--heldout" in sys.argv  # only after the dev decision is frozen (description_decision_frozen.json)
ONLY = next((a.split("=", 1)[1].split(",") for a in sys.argv if a.startswith("--variants=")), None)
CPT = 3.36
CAPS = {"L128": 128, "L512": 512, "L1024": 1024, "L1800": 1800}
DESC = ("architecture", "description", "structure", "layout", "features", "design", "interior", "exterior", "geography",
        "geology", "landscape", "topography", "flora", "fauna", "wildlife", "attractions", "tourism", "access", "location",
        "sculpture", "carvings", "paintings", "temple", "fort", "palace", "complex", "lake", "falls", "cave", "festival",
        "culture", "religious", "worship")
SKIP = ("see also", "references", "notes", "external links", "further reading", "bibliography", "gallery", "sources",
        "citations", "footnotes")


def full_article(title: str):
    from common import fetch_json  # same request as wikipedia_more.sections -> shared raw cache
    payload, ts = fetch_json("wikipedia", "https://en.wikipedia.org/w/api.php", params={
        "action": "query", "prop": "extracts|revisions", "rvprop": "ids", "explaintext": 1,
        "exsectionformat": "wiki", "titles": title, "format": "json", "formatversion": 2, "redirects": 1})
    pages = payload["query"].get("pages", [])
    return (pages[0].get("extract") or "") if pages else ""


_HEAD = re.compile(r"^(={2,4})\s*(.+?)\s*\1\s*$", re.M)


def ordered_material(db, pid):
    name, cat, state, dest, enwiki = db.execute(
        "SELECT name, category, state, destination, wikipedia_title FROM places WHERE place_id=?", (pid,)).fetchone()
    prod = db.execute("SELECT embed_text FROM places WHERE place_id=?", (pid,)).fetchone()[0]
    head = prod.split(". ", 2)
    head = ". ".join(head[:2]) + "." if len(head) > 2 else prod[:120]
    wv = [r[0] for r in db.execute("SELECT excerpt FROM sources WHERE place_id=? AND kind LIKE 'wikivoyage%' "
                                   "ORDER BY source_id", (pid,))]
    parts = [head] + wv
    if enwiki:
        art = full_article(enwiki)
        m = _HEAD.search(art)
        lead = art[:m.start()].strip() if m else art.strip()
        secs, last, h = [], 0, None
        for mm in _HEAD.finditer(art):
            if h is not None:
                secs.append((h, art[last:mm.start()].strip()))
            h, last = mm.group(2), mm.end()
        if h is not None:
            secs.append((h, art[last:].strip()))
        secs = [(hh, b) for hh, b in secs if b and not any(s in hh.lower() for s in SKIP)]
        desc = [b for hh, b in secs if any(w in hh.lower() for w in DESC)]
        hist = [b for hh, b in secs if "histor" in hh.lower() and not any(w in hh.lower() for w in DESC)]
        other = [b for hh, b in secs if b not in desc and b not in hist]
        parts += [lead] + desc + hist + other
    al = sorted({r[0] for r in db.execute("SELECT text FROM aliases WHERE place_id=? AND kind IN "
                                          "('wikidata_label','wikidata_alias')", (pid,)) if r[0] != name})
    if al:
        parts.append("Also known as: " + ", ".join(al[:12]) + ".")
    return prod, [re.sub(r"\s+", " ", p).strip() for p in parts if p and p.strip()]


def cut(parts, cap_tokens):
    limit = int(cap_tokens * CPT)
    out = ""
    for p in parts:
        for s in re.split(r"(?<=[.!?।])\s+", p):
            if len(out) + len(s) + 1 > limit:
                return out.strip()
            out += s + " "
    return out.strip()


def main():
    cur = __import__("os").getenv("PATA_INDEX_VERSION") or (config.INDEX_DIR / "CURRENT").read_text().strip()
    V0 = np.load(config.INDEX_DIR / cur / "vectors.npy")
    ids = json.loads((config.INDEX_DIR / cur / "ids.json").read_text())
    pos = {p: i for i, p in enumerate(ids)}
    db = sqlite3.connect(config.DB_PATH)
    meta = {r[0]: {"kind": r[1], "state": r[2]} for r in db.execute("SELECT place_id, record_kind, state FROM places")}
    instr = config.PARAM2_QUERY_INSTRUCTION
    qc = sqlite3.connect(ROOT / "evaluation/private/query_vectors.sqlite")
    id_rank = np.argsort(np.argsort(np.array(ids, dtype=object)))
    kinds_ok = np.array([meta[p]["kind"] in PRODUCT_DEFAULT_KINDS for p in ids])
    dev = []
    for q in load_queries(set(ids)):
        t = [p for p in (q.get("target_place_ids") or []) if p in pos]
        if (q.get("split") == "dev") == HELDOUT or not t or q.get("out_of_corpus"):
            continue
        key = text_hash("EVALQ\x00INSTR\x00" + instr + "\x00" + q["text"])
        r = qc.execute("SELECT vec FROM emb WHERE h=?", (key,)).fetchone()
        if r is None:
            continue
        mask = kinds_ok.copy()
        st = (q.get("filters") or {}).get("states")
        if st:
            mask &= np.array([meta[p]["state"] in st for p in ids])
        dev.append({"q": q, "v": np.frombuffer(r[0], dtype=np.float32), "mask": mask, "t": set(t)})

    def ranks(M):
        out = []
        hub = Counter()
        for d in dev:
            s = M @ d["v"]
            s[~d["mask"]] = -9.0
            order = np.lexsort((id_rank, -s))[:50]
            hub.update(ids[j] for j in order[:10])
            out.append(next((k + 1 for k, j in enumerate(order) if ids[j] in d["t"]), None))
        return out, hub

    base_ranks, _ = ranks(V0)
    # ---- fixed pilot set: dev targets, then competitors ranked above them (round-robin) ----
    pilot, comp_lists = [], []
    for d in dev:
        pilot += [p for p in sorted(d["t"]) if p not in pilot]
        s = V0 @ d["v"]
        s[~d["mask"]] = -9.0
        comp_lists.append([ids[j] for j in np.lexsort((id_rank, -s))[:20] if ids[j] not in d["t"]])
    k = 0
    while len(pilot) < PILOT_SIZE and k < 20:
        for cl in comp_lists:
            if k < len(cl) and cl[k] not in pilot and len(pilot) < PILOT_SIZE:
                pilot.append(cl[k])
        k += 1
    texts = {vn: {} for vn in list(CAPS) + ["E_native"] if not ONLY or vn in ONLY}
    actual = {vn: {} for vn in texts}
    for pid in pilot:
        prod, parts = ordered_material(db, pid)
        for vn, cap in CAPS.items():
            if vn in texts:
                texts[vn][pid] = cut(parts, cap) or prod
        if "E_native" not in texts:
            continue
        e = db.execute("SELECT text FROM ablation_texts WHERE place_id=? AND variant='E_native'", (pid,)).fetchone()
        texts["E_native"][pid] = e[0] if e else prod
    cache = EmbeddingCache()
    if "--dry-run" in sys.argv:
        for vn, tx in texts.items():
            unc = [t for t in tx.values() if cache.get(text_hash(t)) is None]
            print(f"{vn:9s} docs={len(tx)} uncached={len(unc)} est_tokens={int(sum(len(t) for t in unc) / CPT)} "
                  f"median_chars={int(np.median([len(t) for t in tx.values()]))}")
        print("pilot:", len(pilot), "dev queries:", len(dev))
        return
    client = Param2Client(db_path=ROOT / "data" / "pata.sqlite")
    res = {"B_production": {}}
    br, bh = base_ranks, ranks(V0)[1]
    res["B_production"] = {"ranks": br, "hub_max": max(bh.values()), "hub_top10share": round(sum(c for _, c in bh.most_common(10)) / sum(bh.values()), 3)}
    tok_before = db.execute("SELECT coalesce(sum(prompt_tokens),0) FROM model_calls").fetchone()[0]
    for vn, tx in texts.items():
        need = list(tx)
        t0 = time.perf_counter()
        before = db.execute("SELECT coalesce(sum(prompt_tokens),0) FROM model_calls").fetchone()[0]
        vecs = client.embed_documents([tx[p] for p in need], purpose="experiment_description_pilot", cache=cache)
        spent = sqlite3.connect(config.DB_PATH).execute("SELECT coalesce(sum(prompt_tokens),0) FROM model_calls").fetchone()[0] - before
        M = V0.copy()
        for p, v in zip(need, vecs):
            M[pos[p]] = v
        rk, hub = ranks(M)
        lens = [len(tx[p]) for p in need]
        res[vn] = {"ranks": rk, "hub_max": max(hub.values()), "hub_top10share": round(sum(c for _, c in hub.most_common(10)) / sum(hub.values()), 3),
                   "chars_median": int(np.median(lens)), "chars_max": max(lens), "est_tokens_median": int(np.median(lens) / CPT),
                   "places_reaching_cap": (sum(l >= 0.9 * CAPS[vn] * CPT for l in lens) if vn in CAPS else None),
                   "indexing_tokens_spent": int(spent), "embed_seconds": round(time.perf_counter() - t0, 1)}
    def m(rk):
        n = len(rk)
        return {"n": n, **{f"hit@{k}": round(sum(bool(r) and r <= k for r in rk) / n, 3) for k in (1, 5, 10, 20)},
                "mrr": round(sum(1 / r for r in rk if r) / n, 3)}
    langs = [d["q"]["language"] for d in dev]
    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "index_version": cur,
           "split": "held-out (validation+test) - decision frozen on dev beforehand" if HELDOUT else "dev only (seed dev + web dev, non-Twin)", "n_queries": len(dev), "pilot_size": len(pilot),
           "query_instruction": instr, "chars_per_token_used": CPT,
           "design": __doc__, "pilot_ids": pilot, "variants": {}}
    for vn, r in res.items():
        out["variants"][vn] = {**{k: v for k, v in r.items() if k != "ranks"}, "all": m(r["ranks"]),
                               "by_language": {l: m([x for x, ll in zip(r["ranks"], langs) if ll == l]) for l in sorted(set(langs))},
                               "per_query": {d["q"]["id"]: x for d, x in zip(dev, r["ranks"])}}
    (ROOT / "docs/evidence" / ("description_length_ablation_heldout.json" if HELDOUT else "description_length_ablation.json")).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for vn, r in out["variants"].items():
        print(f"{vn:13s} {r['all']} hubmax={r['hub_max']} share={r['hub_top10share']} "
              f"chars_med={r.get('chars_median')} reach={r.get('places_reaching_cap')} tokens={r.get('indexing_tokens_spent')}")


if __name__ == "__main__":
    main()
