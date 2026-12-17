"""Build the web-sourced evaluation set from annotations_v1.json.

Deterministic, no model calls. Steps:
 1. Resolve target / acceptable / reference place ids against the CURRENT database + index by exact
    (case/diacritic-folded) name or alias match, within the annotated state. Explicit 'ids' are kept
    only if they still exist.
 2. expected_index_status: searchable (in the vector index) | browse_only (in DB, no vector)
    | absent (not in DB) | out_of_coverage (outside the 8 states) | no_valid_answer.
 3. Leakage check: character 6-gram containment of every query against every indexed document text and
    every stored source excerpt. Flags queries whose 6-grams are > LEAK_THRESHOLD contained in one doc,
    or that share a >= 40-character substring with it. Flagged queries are reported, never silently kept.
 4. Split dev / validation / test grouped so that records from the same source page AND records that share
    a target destination never straddle splits (union-find), balanced deterministically by sha256 order.
Writes evaluation/web_sourced/queries_web_v1.jsonl, docs/evidence/source_manifest.csv,
docs/evidence/web_sourced/leakage_report.json, docs/evidence/web_sourced/summary.json.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
DB = ROOT / "data" / "pata.sqlite"
STATES = {"Maharashtra", "Kerala", "Karnataka", "Tamil Nadu", "Rajasthan", "Uttarakhand", "Himachal Pradesh", "Goa"}
LEAK_THRESHOLD = 0.5
SPLIT_TARGET = {"dev": 0.35, "validation": 0.2, "test": 0.45}


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").casefold()
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())


def grams(s: str, n: int = 6) -> set[str]:
    s = " ".join(unicodedata.normalize("NFC", s.casefold()).split())
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def longest_common_substring(a: str, b: str) -> int:
    # bounded DP over short query strings only
    a = a.casefold(); b = b.casefold()
    best = 0
    prev = [0] * (len(b) + 1)
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        ai = a[i - 1]
        for j in range(1, len(b) + 1):
            if ai == b[j - 1]:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best = cur[j]
        prev = cur
    return best


def main():
    ann = json.loads((HERE / "annotations_v1.json").read_text())
    conn = sqlite3.connect(DB)
    cur_ver = os.getenv("PATA_INDEX_VERSION") or (ROOT / "data" / "index" / "CURRENT").read_text().strip()
    indexed = set(json.loads((ROOT / "data" / "index" / cur_ver / "ids.json").read_text()))
    places = {r[0]: {"name": r[1], "state": r[2], "destination": r[3], "has_text": r[4]}
              for r in conn.execute("SELECT place_id, name, state, destination, embed_text IS NOT NULL FROM places")}
    by_name = defaultdict(set)
    for pid, p in places.items():
        by_name[(fold(p["name"]), p["state"])].add(pid)
    for pid, text in conn.execute("SELECT place_id, text FROM aliases"):
        if pid in places:
            by_name[(fold(text), places[pid]["state"])].add(pid)

    def resolve(names, state, restrict_dest=None):
        out = set()
        for n in names or []:
            for st in ([state] if state else STATES):
                out |= by_name.get((fold(n), st), set())
        if restrict_dest:
            out = {p for p in out if places[p]["destination"] == restrict_dest}
        return out

    def status_of(pids):
        if any(p in indexed for p in pids):
            return "searchable"
        if any(p in places for p in pids):
            return "browse_only"
        return "absent"

    recs = []
    counters = Counter()
    for k, r in enumerate(ann["records"], 1):
        mode = r["mode"]
        src = ann["sources"][r["src"]]
        state = r.get("state") or (r.get("geo") or {}).get("state")
        qid = f"web_{mode[:2]}_{k:03d}"
        out = {
            "query_id": qid, "query_text": r["text"], "original_language": src["language"],
            "language_category": {"hi": "hindi_devanagari", "mr": "marathi_devanagari", "ta": "tamil_script",
                                  "en": "english"}[r["lang"]],
            "search_mode": mode, "query_origin": "web_sourced",
            "source_url": src["url"], "source_site": src["site"], "source_type": src["type"],
            "source_date": src["source_date"], "access_date": ann["access_date"],
            "reuse_notes": ("CC BY-SA 4.0 question; paraphrased, attribution by URL" if src.get("license")
                            else "copyrighted user post; only a short assistant-written paraphrase and the URL are stored; no verbatim text redistributed"),
            "transformation_type": "assistant_paraphrase_name_masked" if mode == "recall" else "assistant_paraphrase_of_request",
            "transformation_note": r.get("transformation_note"),
            "target_place_name": r.get("target"), "target_place_id": None, "acceptable_place_ids": [],
            "reference_place_name": r.get("reference"), "reference_place_ids": [],
            "community_recommended": r.get("community"),
            "geographical_constraints": r.get("geo") or ({"state": state} if state else {}),
            "semantic_requirements": r.get("semantic", []),
            "ambiguity": r.get("ambiguity"),
            "expected_index_status": None,
            "annotation_status": "provisional_assistant_annotation",
            "label_basis": r.get("label_basis") or ("source page names the place the author visited" if mode == "recall"
                                                    else "places recommended in replies / by the author on the source page"),
            "split": None, "dataset_version": ann["dataset_version"],
        }
        if mode == "recall":
            ids = {i for i in r.get("ids", []) if i in places} | resolve(r.get("match"), state)
            container = {i for i in r.get("accept_container", []) if i in places}
            container |= resolve(r.get("accept_container_match"), state)  # the town/complex containing the target
            out["target_place_id"] = sorted(ids)[0] if ids else None
            out["acceptable_place_ids"] = sorted(ids | container)
            out["acceptable_container_ids"] = sorted(container)
            if r.get("out_of_coverage") or (state and state not in STATES):
                st = "out_of_coverage"
            else:
                st = status_of(ids)
                if st != "searchable" and any(c in indexed for c in container):
                    st = "searchable_container_only"
            out["expected_index_status"] = st
            out["group_dest"] = state + "|" + (places[sorted(ids)[0]]["destination"] if ids else r["target"])
        else:
            ids = {i for i in r.get("ids_any", []) if i in places}
            ids |= resolve(r.get("match_any_strict"), state, r.get("restrict_destination"))
            out["acceptable_place_ids"] = sorted(ids)
            if mode == "twin":
                ref = {i for i in r.get("reference_ids", []) if i in places} | resolve(r.get("reference_match"), state or "Maharashtra")
                if not ref:
                    ref = resolve(r.get("reference_match"), None)
                out["reference_place_ids"] = sorted(ref)
            if r.get("out_of_coverage"):
                st = "out_of_coverage"
            elif r.get("no_valid_answer_under_constraint"):
                st = "no_valid_answer"
                out["constraint_free_acceptable_ids"] = sorted(resolve(r.get("constraint_free_acceptable"), None))
            else:
                st = status_of(ids)
            if mode == "twin" and not any(p in indexed for p in out["reference_place_ids"]):
                st = st + "|reference_not_searchable"
            out["expected_index_status"] = st
            out["group_dest"] = (state or "") + "|" + ((r.get("geo") or {}).get("near") or r.get("reference") or "")
        out["_src_key"] = r["src"]
        counters[(mode, out["expected_index_status"])] += 1
        recs.append(out)

    # ---- leakage check -------------------------------------------------------------------
    docs = [(pid, t) for pid, t in conn.execute("SELECT place_id, embed_text FROM places WHERE embed_text IS NOT NULL")]
    docs += [(f"src:{pid}", t) for pid, t in conn.execute("SELECT place_id, excerpt FROM sources WHERE excerpt IS NOT NULL AND length(excerpt) > 40")]
    doc_grams = [(pid, t, grams(t)) for pid, t in docs]
    leak = []
    for r in recs:
        qg = grams(r["query_text"])
        if not qg:
            continue
        best = (0.0, None, None)
        for pid, t, g in doc_grams:
            c = len(qg & g) / len(qg)
            if c > best[0]:
                best = (c, pid, t)
        lcs = longest_common_substring(r["query_text"], best[2]) if best[2] else 0
        r["leakage_max_containment"] = round(best[0], 3)
        r["leakage_flag"] = bool(best[0] > LEAK_THRESHOLD or lcs >= 40)
        leak.append({"query_id": r["query_id"], "max_6gram_containment": round(best[0], 3), "closest_doc": best[1],
                     "longest_common_substring": lcs, "flag": r["leakage_flag"]})

    # ---- grouped split ---------------------------------------------------------------------
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        parent[find(a)] = find(b)

    for r in recs:
        union("S:" + r["_src_key"], "D:" + r["group_dest"])
    groups = defaultdict(list)
    for r in recs:
        groups[find("S:" + r["_src_key"])].append(r)
    order = sorted(groups, key=lambda g: hashlib.sha256(g.encode()).hexdigest())
    # Splits of v1 records are FROZEN (decisions were already made on dev): records added later never move an
    # existing record. A new record that shares a source page or destination with a frozen group joins its split.
    frozen_path = HERE / "splits_frozen_v1.json"
    frozen = json.loads(frozen_path.read_text()) if frozen_path.exists() else {}
    have = Counter()
    split_conflicts = []
    total = len(recs)
    for g in order:
        fl = [frozen[r["query_id"]] for r in groups[g] if r["query_id"] in frozen]
        if fl:
            # A later dataset version can link groups that were separate when v1 was frozen (e.g. a new place
            # record now resolves two targets to the same destination). Frozen records always keep their split;
            # unfrozen members join the most common frozen split of the group. Conflicts are counted and reported.
            if len(set(fl)) > 1:
                split_conflicts.append({"group": g, "splits": sorted(set(fl))})
            maj = Counter(fl).most_common(1)[0][0]
            for r in groups[g]:
                r["split"] = frozen.get(r["query_id"], maj)
                have[r["split"]] += 1
    for g in order:
        if groups[g][0].get("split"):
            continue
        n = len(groups[g])
        # assign to the split with the largest remaining deficit
        split = max(SPLIT_TARGET, key=lambda s: SPLIT_TARGET[s] * total - have[s])
        for r in groups[g]:
            r["split"] = split
        have[split] += n

    for r in recs:
        r.pop("_src_key", None)
        r.pop("group_dest", None)
    with open(ROOT / "evaluation/web_sourced/queries_web_v1.jsonl", "w") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (HERE / "leakage_report.json").write_text(json.dumps({"threshold": LEAK_THRESHOLD, "lcs_chars": 40, "rows": leak}, indent=1, ensure_ascii=False))

    srcs = ann["sources"]
    used = Counter(r["source_url"] for r in recs)
    with open(ROOT / "docs/evidence" / "source_manifest.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source_key", "url", "site", "type", "language", "source_date", "access_date", "license_or_terms_note", "records_derived", "stored_content"])
        for key, s in srcs.items():
            w.writerow([key, s["url"], s["site"], s["type"], s["language"], s["source_date"], ann["access_date"],
                        s.get("license", "all rights reserved by author/site; used for non-commercial evaluation only"),
                        used.get(s["url"], 0), "URL + short assistant paraphrase; no verbatim text"])

    summ = {
        "dataset_version": ann["dataset_version"], "index_version": cur_ver, "n": total,
        "by_mode": dict(Counter(r["search_mode"] for r in recs)),
        "by_language": dict(Counter(r["original_language"] for r in recs)),
        "by_split": dict(Counter(r["split"] for r in recs)),
        "frozen_split_conflicts": split_conflicts,
        "by_mode_split": {f"{m}/{s}": c for (m, s), c in Counter((r["search_mode"], r["split"]) for r in recs).items()},
        "by_status": {f"{m}/{s}": c for (m, s), c in counters.items()},
        "leakage_flagged": [x["query_id"] for x in leak if x["flag"]],
        "max_containment": max(x["max_6gram_containment"] for x in leak),
        "sources_used": len(used),
    }
    (HERE / "summary.json").write_text(json.dumps(summ, indent=1, ensure_ascii=False))
    print(json.dumps(summ, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
