"""Wikidata connector (structured data, CC0).

discover : bounded SPARQL listing Indian items that have an English Wikivoyage page,
           with coordinates and state. Output data/processed/wv_destinations_index.json
entities : batch wbgetentities for QIDs found by other connectors (labels, aliases,
           P31, P625, P18, P2044, P131, enwiki sitelink). Output data/processed/wikidata_entities.jsonl
"""
from __future__ import annotations

import argparse
import json
import re
import sys

from common import config, fetch_json, read_jsonl, write_jsonl

SPARQL = "https://query.wikidata.org/sparql"
API = "https://www.wikidata.org/w/api.php"
LANGS = ["en", "hi", "mr", "ta", "te", "kn", "ml", "bn", "gu", "pa", "or", "as", "ur", "ne", "sa", "kok"]

# Q12443800 = state of India (verified 2026-12-16), Q467745 = union territory of India
DISCOVER_Q = """
SELECT ?item ?article ?coord ?state ?stateLabel WHERE {
  ?article schema:about ?item ; schema:isPartOf <https://en.wikivoyage.org/> .
  ?item wdt:P17 wd:Q668 ; wdt:P625 ?coord .
  OPTIONAL { ?item wdt:P131* ?state . ?state wdt:P31 ?stype . VALUES ?stype { wd:Q12443800 wd:Q467745 } }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
"""


def discover():
    payload, ts = fetch_json("wikidata_sparql", SPARQL, params={"query": DISCOVER_Q, "format": "json"})
    out = {}
    for b in payload["results"]["bindings"]:
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        title = b["article"]["value"].split("/wiki/", 1)[1]
        from urllib.parse import unquote
        title = unquote(title).replace("_", " ")
        m = re.search(r"^Point\(([-\d.eE]+) ([-\d.eE]+)\)$", b["coord"]["value"].strip())
        if not m:  # non-Earth globe or unknown value
            continue
        lon, lat = m.group(1), m.group(2)
        rec = out.setdefault(qid, {"qid": qid, "title": title, "lat": float(lat), "lon": float(lon),
                                   "states": [], "retrieved_at": ts})
        st = b.get("stateLabel", {}).get("value")
        if st and st not in rec["states"]:
            rec["states"].append(st)
    path = config.PROCESSED_DIR / "wv_destinations_index.json"
    path.write_text(json.dumps(list(out.values()), ensure_ascii=False, indent=1))
    from collections import Counter
    c = Counter(s for r in out.values() for s in (r["states"] or ["(unknown)"]))
    print(f"{len(out)} Indian Wikivoyage destinations with coordinates")
    for s, n in c.most_common(40):
        print(f"  {n:4d}  {s}")


def _claim_values(ent, pid):
    vals = []
    for c in ent.get("claims", {}).get(pid, []):
        dv = c.get("mainsnak", {}).get("datavalue")
        if dv:
            vals.append(dv["value"])
    return vals


def entities(qids: list[str]) -> list[dict]:
    rows = []
    qids = sorted({q for q in qids if q and q.startswith("Q")})
    for i in range(0, len(qids), 50):
        batch = qids[i:i + 50]
        try:
            payload, ts = fetch_json("wikidata_api", API, params={
                "action": "wbgetentities", "ids": "|".join(batch), "format": "json",
                "props": "labels|aliases|claims|sitelinks", "languages": "|".join(LANGS),
                "sitefilter": "enwiki|enwikivoyage"})  # read-only: no maxlag (WDQS lag blocks it)
        except RuntimeError as e:
            print(f"  batch {i} failed: {e}")
            continue
        for qid, ent in payload.get("entities", {}).items():
            if "missing" in ent:
                continue
            coord = _claim_values(ent, "P625")
            elev = _claim_values(ent, "P2044")
            rows.append({
                "qid": ent.get("id", qid),
                "labels": {k: v["value"] for k, v in ent.get("labels", {}).items()},
                "aliases": {k: [a["value"] for a in v] for k, v in ent.get("aliases", {}).items()},
                "p31": [v["id"] for v in _claim_values(ent, "P31") if isinstance(v, dict)],
                "p131": [v["id"] for v in _claim_values(ent, "P131") if isinstance(v, dict)],
                "p17": [v["id"] for v in _claim_values(ent, "P17") if isinstance(v, dict)],
                "coord": ({"lat": coord[0]["latitude"], "lon": coord[0]["longitude"]} if coord else None),
                "image": (_claim_values(ent, "P18") or [None])[0],
                "elevation_m": (float(elev[0]["amount"]) if elev and elev[0].get("unit", "").endswith("Q11573") else None),
                "enwiki": ent.get("sitelinks", {}).get("enwiki", {}).get("title"),
                "retrieved_at": ts,
            })
        print(f"  entities {min(i + 50, len(qids))}/{len(qids)}", flush=True)
    return rows


def class_labels(class_qids: list[str]) -> dict:
    out = {}
    q = sorted(set(class_qids))
    for i in range(0, len(q), 50):
        payload, _ = fetch_json("wikidata_api", API, params={
            "action": "wbgetentities", "ids": "|".join(q[i:i + 50]), "format": "json",
            "props": "labels", "languages": "en"})
        for qid, ent in payload.get("entities", {}).items():
            out[qid] = ent.get("labels", {}).get("en", {}).get("value", "")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["discover", "entities"])
    a = ap.parse_args()
    if a.cmd == "discover":
        discover()
    else:
        listings = read_jsonl(config.PROCESSED_DIR / "wv_listings.jsonl")
        dests = read_jsonl(config.PROCESSED_DIR / "wv_destinations.jsonl")
        qids = [r.get("wikidata") for r in listings + dests]
        rows = entities(qids)
        write_jsonl(config.PROCESSED_DIR / "wikidata_entities.jsonl", rows)
        cl = class_labels([c for r in rows for c in r["p31"]] + [c for r in rows for c in r["p131"]])
        (config.PROCESSED_DIR / "wikidata_class_labels.json").write_text(json.dumps(cl, ensure_ascii=False, indent=1))
        print(f"{len(rows)} entities, {len(cl)} class/admin labels")
