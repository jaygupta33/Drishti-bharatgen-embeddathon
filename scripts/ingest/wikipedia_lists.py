"""Coverage from Wikipedia's curated, state-specific "List of ..." pages (CC BY-SA; links + coordinates + Wikidata IDs).

Systematic, category-based selection: list pages are found by title keywords (temples, forts, monuments, caves, lakes,
dams, peaks, beaches, museums, palaces ...) per covered state (data/processed/wp_list_pages.json); evaluation place names
are never used. Every linked article that has coordinates and a Wikidata item is a candidate; coordinates must fall
inside the state's padded extent (from places Drishti already has in that state) so links to other states are dropped.
New candidates are appended to wd_expand_selected.json (group "wikipedia_list") without removing earlier selections,
then the normal pipeline runs: wikidata_expand.py entities -> wikipedia.py -> commons.py -> build_places.py.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import fetch_json, read_jsonl  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "data" / "processed"
API = "https://en.wikipedia.org/w/api.php"


def links_with_coords(title):
    out, cont = [], {}
    for _ in range(20):
        payload, _ = fetch_json("wikipedia", API, params={
            "action": "query", "generator": "links", "titles": title, "gpllimit": "max", "gplnamespace": 0,
            "prop": "pageprops|coordinates", "ppprop": "wikibase_item", "colimit": "max", "format": "json",
            "formatversion": 2, "redirects": 1, **cont})
        for pg in payload.get("query", {}).get("pages", []):
            q = (pg.get("pageprops") or {}).get("wikibase_item")
            co = pg.get("coordinates")
            if q and co:
                out.append({"qid": q, "title": pg["title"], "lat": co[0]["lat"], "lon": co[0]["lon"]})
        if "continue" not in payload:
            break
        cont = payload["continue"]
    return out


def main():
    lists = json.loads((P / "wp_list_pages.json").read_text())
    db = sqlite3.connect(ROOT / "data" / "pata.sqlite")
    ext = {st: db.execute("SELECT min(lat)-0.3, max(lat)+0.3, min(lon)-0.3, max(lon)+0.3 FROM places WHERE state=?",
                          (st,)).fetchone() for st in lists}
    have = {e["qid"] for f in ("wikidata_entities.jsonl", "wikidata_expand_entities.jsonl") for e in read_jsonl(P / f)}
    have |= {l.get("wikidata") for l in read_jsonl(P / "wv_listings.jsonl") if l.get("wikidata")}
    have |= {d.get("qid") for d in read_jsonl(P / "wv_destinations.jsonl") if d.get("qid")}
    sel_path = P / "wd_expand_selected.json"
    sel = json.loads(sel_path.read_text())
    have |= {c["qid"] for c in sel}
    new, stats = {}, {}
    for st, titles in lists.items():
        a, b, c, d = ext[st]
        for t in titles:
            got = links_with_coords(t)
            inside = [x for x in got if a <= x["lat"] <= b and c <= x["lon"] <= d]
            add = [x for x in inside if x["qid"] not in have and x["qid"] not in new]
            for x in add:
                new[x["qid"]] = {"qid": x["qid"], "state": st, "group": "wikipedia_list", "sitelinks": 0,
                                 "list_page": t, "label": x["title"]}
            stats[t] = {"links_with_coords": len(got), "inside_state": len(inside), "new": len(add)}
            print(f"  {st} | {t}: {len(got)} with coords, {len(inside)} inside, {len(add)} new", flush=True)
    (P / "wp_list_candidates.json").write_text(json.dumps({"stats": stats, "candidates": list(new.values())}, indent=1))
    if "--append" in sys.argv:
        sel_path.write_text(json.dumps(sel + list(new.values()), indent=0, ensure_ascii=False))
    by = {}
    for x in new.values():
        by[x["state"]] = by.get(x["state"], 0) + 1
    print(f"{len(new)} new places from {sum(len(v) for v in lists.values())} list pages: {by}"
          + (" (appended to selection)" if "--append" in sys.argv else " (dry run; pass --append)"))


if __name__ == "__main__":
    main()
