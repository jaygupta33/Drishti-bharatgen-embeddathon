"""Systematic coverage expansion from Wikidata (CC0), by state and place category.

Why: the first dataset took only the 40 longest Wikivoyage pages per state, which missed well-known public
places (gaps found during development: e.g. famous caves, sea forts, waterfalls). This connector does NOT
look at any evaluation list. It asks Wikidata, for each of the 8 covered states and each category group,
for items that have coordinates and an English Wikipedia article, ranks them by number of Wikimedia
sitelinks (a deterministic notability proxy) and keeps the top N per group and state.

Steps (each cached and resumable through common.fetch_json):
  verify   : check that every class / state QID has the expected English label (guards against wrong QIDs)
  discover : one SPARQL query per (state, group)      -> data/processed/wd_expand_candidates.jsonl
  select   : drop QIDs already present, cap per group/state -> data/processed/wd_expand_selected.json
  entities : wbgetentities for the selected QIDs      -> data/processed/wikidata_expand_entities.jsonl
Then run wikipedia.py and commons.py (they read both entity files) and scripts/build_places.py.
"""
from __future__ import annotations

import argparse
import json
import sys

from common import config, fetch_json, read_jsonl, write_jsonl
from wikidata import API, SPARQL, class_labels, entities

STATES = {  # QID: expected English label (verified at run time by `verify`)
    "Q1191": "Maharashtra", "Q1186": "Kerala", "Q1185": "Karnataka", "Q1445": "Tamil Nadu",
    "Q1437": "Rajasthan", "Q1499": "Uttarakhand", "Q1177": "Himachal Pradesh", "Q1171": "Goa",
}
GROUPS = {  # group: {class QID: expected label substring}; labels checked against Wikidata before use
    "worship": {"Q842402": "hindu temple", "Q44539": "temple", "Q2613100": "jain temple", "Q5393308": "buddhist temple",
                "Q337986": "gurdwara", "Q32815": "mosque", "Q2639699": "dargah", "Q16970": "church", "Q180987": "stupa"},
    "fort_palace": {"Q1785071": "fort", "Q57831": "fortress", "Q23413": "castle", "Q16560": "palace"},
    "cave": {"Q35509": "cave", "Q2232001": "show cave"},
    "water": {"Q34038": "waterfall", "Q23397": "lake", "Q131681": "reservoir", "Q40080": "beach",
              "Q23442": "island", "Q12323": "dam"},
    "nature": {"Q46169": "national park", "Q1377575": "wildlife", "Q2393184": "hill station", "Q54050": "hill",
               "Q8502": "mountain", "Q6017969": "viewpoint"},
    "heritage": {"Q4989906": "monument", "Q839954": "archaeological site", "Q1473950": "stepwell", "Q33506": "museum"},
}
ASI_MONUMENT = "Q17047513"  # heritage designation (P1435): Monument of National Importance
P = config.PROCESSED_DIR


def verify():
    want = {**{q: lab for q, lab in STATES.items()}, ASI_MONUMENT: "monument of national importance"}
    for g in GROUPS.values():
        want.update(g)
    got = class_labels(list(want))
    bad = {q: (exp, got.get(q)) for q, exp in want.items() if exp.lower() not in (got.get(q) or "").lower()}
    if bad:
        raise SystemExit(f"QID label mismatch, refusing to run: {bad}")
    print(f"verified {len(want)} QIDs")


def _query(state: str, group: str, classes: list[str] | None = None, with_asi: bool = True) -> str:
    vals = " ".join(f"wd:{c}" for c in (classes or GROUPS[group]))
    extra = (f"UNION {{ ?item wdt:P1435 wd:{ASI_MONUMENT} . BIND(wd:{ASI_MONUMENT} AS ?cls) }}"
             if group == "heritage" and with_asi else "")
    return f"""SELECT ?item ?cls ?coord ?sl ?title WHERE {{
  {{ VALUES ?cls {{ {vals} }} ?item wdt:P31 ?cls . }} {extra}
  ?item wdt:P131* wd:{state} ; wdt:P625 ?coord ; wikibase:sitelinks ?sl .
  ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?title .
}}"""


def _write_candidates(rows: dict):
    write_jsonl(P / "wd_expand_candidates.jsonl", rows.values())


def discover(cache_only: bool = False):
    """cache_only: assemble candidates from already-cached SPARQL responses only (no network), so completed
    (state, group) results can be processed while slow groups are still being retried."""
    rows = {}
    failed = []
    for sq, sname in STATES.items():
        for g in GROUPS:
            try:
                payload, ts = fetch_json("wikidata_sparql", SPARQL, params={"query": _query(sq, g), "format": "json"}, max_retries=2, cache_only=cache_only)
                bindings = payload["results"]["bindings"]
            except RuntimeError as e:
                # Large groups can time out on the public endpoint: retry one class per query (same semantics).
                if not cache_only:
                    print(f"  {sname}/{g} group query failed ({e}); trying one class at a time", flush=True)
                bindings, ts, bad = [], None, []
                parts = [([c], False) for c in GROUPS[g]] + ([([], True)] if g == "heritage" else [])
                for cls, asi in parts:
                    q = _query(sq, g, cls or ["Q0"], with_asi=asi) if cls else _query(sq, g, ["Q0"], with_asi=True)
                    try:
                        pl, ts = fetch_json("wikidata_sparql", SPARQL, params={"query": q, "format": "json"}, max_retries=3, cache_only=cache_only)
                        bindings += pl["results"]["bindings"]
                    except RuntimeError as e2:
                        bad.append(cls[0] if cls else "ASI")
                        if not cache_only:
                            print(f"    {sname}/{g}/{cls[0] if cls else 'ASI'} failed: {e2}", flush=True)
                if bad:
                    failed.append(f"{sname}/{g}:{','.join(bad)}")
                if ts is None:
                    continue
            n = 0
            for b in bindings:
                qid = b["item"]["value"].rsplit("/", 1)[-1]
                pt = b["coord"]["value"]
                if not pt.startswith("Point("):
                    continue
                lon, lat = (float(x) for x in pt[6:-1].split())
                key = (qid, sname)
                if key in rows:
                    continue
                rows[key] = {"qid": qid, "state": sname, "group": g, "cls": b["cls"]["value"].rsplit("/", 1)[-1],
                             "lat": lat, "lon": lon, "sitelinks": int(b["sl"]["value"]), "enwiki": b["title"]["value"],
                             "retrieved_at": ts}
                n += 1
            print(f"  {sname:18s} {g:12s} {n}", flush=True)
            _write_candidates(rows)  # incremental: downstream steps can use completed groups now
    _write_candidates(rows)
    print(f"{len(rows)} candidates; failed groups: {failed or 'none'}")
    (P / "wd_expand_failed_groups.json").write_text(json.dumps(failed))
    return 3 if failed else 0


DISTRICT_OF_INDIA = "Q1149652"  # class: district of India (label verified at run time)


def _district_query(district: str, group: str, classes: list[str] | None = None, with_asi: bool = True) -> str:
    """Same semantics as _query, scoped to one district (much cheaper than P131* over a whole state)."""
    return _query(district, group, classes, with_asi)


def discover_districts(cache_only: bool = False):
    """Fallback for (state, group) pairs that failed in `discover`: one query per district of that state.
    Results go to wd_expand_candidates_district.jsonl (written after every query) and `select` merges them."""
    if class_labels([DISTRICT_OF_INDIA]).get(DISTRICT_OF_INDIA, "").lower() != "district of india":
        raise SystemExit("district class QID label mismatch")
    failed_pairs = json.loads((P / "wd_expand_failed_groups.json").read_text())
    todo: dict[str, list[str]] = {}
    for f in failed_pairs:
        sname, g = f.split(":")[0].split("/")
        todo.setdefault(sname, []).append(g)
    out_path = P / "wd_expand_candidates_district.jsonl"
    rows = {(r["qid"], r["state"]): r for r in read_jsonl(out_path)} if out_path.exists() else {}
    still = []
    for sq, sname in STATES.items():
        if sname not in todo:
            continue
        # districts may sit under an administrative division (e.g. Pune division -> Maharashtra)
        q = f"SELECT DISTINCT ?d WHERE {{ ?d wdt:P31 wd:{DISTRICT_OF_INDIA} ; wdt:P131/wdt:P131? wd:{sq} . }}"
        payload, _ = fetch_json("wikidata_sparql", SPARQL, params={"query": q, "format": "json"}, cache_only=cache_only)
        districts = sorted(b["d"]["value"].rsplit("/", 1)[-1] for b in payload["results"]["bindings"])
        print(f"{sname}: {len(districts)} districts; groups {todo[sname]}", flush=True)
        for g in todo[sname]:
            n = 0
            for d in districts:
                try:
                    pl, ts = fetch_json("wikidata_sparql", SPARQL, params={"query": _district_query(d, g), "format": "json"},
                                        max_retries=3, cache_only=cache_only)
                except RuntimeError as e:
                    still.append(f"{sname}/{g}/{d}")
                    if not cache_only:
                        print(f"   {sname}/{g}/{d} failed: {e}", flush=True)
                    continue
                for b in pl["results"]["bindings"]:
                    qid = b["item"]["value"].rsplit("/", 1)[-1]
                    pt = b["coord"]["value"]
                    if not pt.startswith("Point(") or (qid, sname) in rows:
                        continue
                    lon, lat = (float(x) for x in pt[6:-1].split())
                    rows[(qid, sname)] = {"qid": qid, "state": sname, "group": g, "cls": b["cls"]["value"].rsplit("/", 1)[-1],
                                          "lat": lat, "lon": lon, "sitelinks": int(b["sl"]["value"]),
                                          "enwiki": b["title"]["value"], "retrieved_at": ts, "via": "district"}
                    n += 1
                write_jsonl(out_path, rows.values())
            print(f"  {sname:18s} {g:12s} {n} (by district)", flush=True)
    (P / "wd_expand_failed_districts.json").write_text(json.dumps(still))
    print(f"{len(rows)} district-level candidates; {len(still)} district queries still failing")
    return 3 if still else 0


def select(per_group: int, per_state: int):
    have = set()
    for f in ("wikidata_entities.jsonl",):
        have |= {e["qid"] for e in read_jsonl(P / f)}
    have |= {l.get("wikidata") for l in read_jsonl(P / "wv_listings.jsonl") if l.get("wikidata")}
    have |= {d.get("qid") for d in read_jsonl(P / "wv_destinations.jsonl") if d.get("qid")}
    cands = [c for c in read_jsonl(P / "wd_expand_candidates.jsonl") if c["qid"] not in have]
    dpath = P / "wd_expand_candidates_district.jsonl"
    if dpath.exists():
        known = {(c["qid"], c["state"]) for c in cands}
        cands += [c for c in read_jsonl(dpath) if c["qid"] not in have and (c["qid"], c["state"]) not in known]
    # never drop a place selected by an earlier run (stable records); new candidates only fill remaining room
    prev_path = P / "wd_expand_selected.json"
    prev = json.loads(prev_path.read_text()) if prev_path.exists() else []
    seen, chosen = {c["qid"] for c in prev}, list(prev)
    for sname in STATES.values():
        st = []
        for g in GROUPS:
            grp = sorted((c for c in cands if c["state"] == sname and c["group"] == g and c["qid"] not in seen),
                         key=lambda c: (-c["sitelinks"], c["qid"]))[:per_group]
            st.extend(grp)
        room = per_state - sum(1 for c in prev if c["state"] == sname)
        st = sorted(st, key=lambda c: (-c["sitelinks"], c["qid"]))[:max(0, room)]
        seen |= {c["qid"] for c in st}
        chosen.extend(st)
    (P / "wd_expand_selected.json").write_text(json.dumps(chosen, indent=0, ensure_ascii=False))
    by = {}
    for c in chosen:
        by.setdefault(c["state"], 0)
        by[c["state"]] += 1
    print(f"{len(cands)} new candidates; selected {len(chosen)} (per group <= {per_group}, per state <= {per_state}): {by}")


def fetch_entities():
    chosen = json.loads((P / "wd_expand_selected.json").read_text())
    rows = entities([c["qid"] for c in chosen])
    meta = {c["qid"]: c for c in chosen}
    for r in rows:
        r["expand_state"] = meta[r["qid"]]["state"]
        r["expand_group"] = meta[r["qid"]]["group"]
        r["sitelinks"] = meta[r["qid"]]["sitelinks"]
    write_jsonl(P / "wikidata_expand_entities.jsonl", rows)
    labels_path = P / "wikidata_class_labels.json"
    known = json.loads(labels_path.read_text()) if labels_path.exists() else {}
    new = [c for r in rows for c in r["p31"] + r["p131"] if c not in known]
    if new:
        known.update(class_labels(new))
        labels_path.write_text(json.dumps(known, ensure_ascii=False, indent=1))
    print(f"{len(rows)} expansion entities; {len(new)} new class/admin labels")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["verify", "discover", "districts", "select", "entities", "all"])
    ap.add_argument("--per-group", type=int, default=40)
    ap.add_argument("--per-state", type=int, default=150)
    ap.add_argument("--cache-only", action="store_true", help="discover from cached responses only (no network)")
    a = ap.parse_args()
    if a.cmd in ("verify", "all"):
        verify()
    if a.cmd in ("discover", "all"):
        rc = discover(cache_only=a.cache_only)
        if a.cmd == "discover":
            sys.exit(rc)
    if a.cmd == "districts":
        sys.exit(discover_districts(cache_only=a.cache_only))
    if a.cmd in ("select", "all"):
        select(a.per_group, a.per_state)
    if a.cmd in ("entities", "all"):
        fetch_entities()
