"""Mumbai pilot: Greater Mumbai boundary (OSM relation 7888990, data/processed/mumbai_boundary.geojson) and
source-backed candidate places from Wikipedia pages about Mumbai attractions and heritage structures.

  python scripts/ingest/mumbai_pilot.py candidates [--append]
Candidates: linked articles with coordinates + Wikidata IDs, inside the Greater Mumbai boundary, not already in Drishti.
Also reuses already-collected state list links (wp_list_candidates.json) that fall inside the boundary.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import read_jsonl  # noqa: E402
from backend.app.services.geo_boundary import in_mumbai  # noqa: E402
from common import fetch_json  # noqa: E402
from wikipedia_lists import links_with_coords  # noqa: E402
import re  # noqa: E402

WD = "https://www.wikidata.org/w/api.php"
# Systematic type filter (Wikidata P31 class labels), not place names: keep places people visit and describe
KEEP = re.compile(r"temple|church|basilica|cathedral|chapel|mosque|dargah|masjid|synagogue|fire temple|agiary|"
                  r"gurdwara|shrine|jain|fort|cave|museum|gallery|art centre|park|garden|beach|lake|reservoir|"
                  r"promenade|waterfront|seafront|monument|memorial|statue|fountain|clock tower|lighthouse|"
                  r"heritage|historic|archaeological|tourist attraction|landmark|market|bazaar|island|hill|"
                  r"national park|zoo|aquarium|planetarium|science|tank|stepwell|causeway|bridge|palace|"
                  r"building|tower|theatre|cinema|concert hall|library|neighbourhood|neighborhood|"
                  r"precinct|area|suburb|square|urban landscape", re.I)
DROP = re.compile(r"school|college|universit|institute|company|business|enterprise|railway|station|line|"
                  r"route|road|street|highway|freeway|expressway|event|attack|bombing|election|organi[sz]ation|"
                  r"club|team|stadium|studio|film|mall|shopping cent|hotel|hospital|district of india|"
                  r"administrative|river|dam|office|bank|human|ministry|court", re.I)


def _entities(qids, props):
    out = {}
    for i in range(0, len(qids), 50):
        payload, _ = fetch_json("wikidata_api", WD, params={"action": "wbgetentities", "ids": "|".join(qids[i:i + 50]),
                                                             "props": props, "languages": "en", "format": "json"})
        out.update(payload.get("entities", {}))
    return out


def type_filter(cands):
    ents = _entities([c["qid"] for c in cands], "claims")
    p31 = {q: [c["mainsnak"]["datavalue"]["value"]["id"] for c in e.get("claims", {}).get("P31", [])
               if c["mainsnak"].get("datavalue")] for q, e in ents.items()}
    classes = sorted({k for v in p31.values() for k in v})
    labels = {q: ((e.get("labels") or {}).get("en") or {}).get("value", "") for q, e in _entities(classes, "labels").items()}
    keep, dropped = [], []
    for c in cands:
        ls = [labels.get(k, "") for k in p31.get(c["qid"], [])]
        c["wd_types"] = ls
        ok = any(KEEP.search(l) for l in ls) and not any(DROP.search(l) for l in ls)
        (keep if ok else dropped).append(c)
    return keep, dropped

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "data" / "processed"
PAGES = ["List of tourist attractions in Mumbai", "Heritage structures in Mumbai"]


def main():
    have = {e["qid"] for f in ("wikidata_entities.jsonl",) for e in read_jsonl(P / f)}
    have |= {l.get("wikidata") for l in read_jsonl(P / "wv_listings.jsonl") if l.get("wikidata")}
    have |= {d.get("qid") for d in read_jsonl(P / "wv_destinations.jsonl") if d.get("qid")}
    sel_path = P / "wd_expand_selected.json"
    base = json.loads((P / "wd_expand_selected.before_lists.json").read_text())  # nationwide list additions dropped
    have |= {c["qid"] for c in base}
    new, stats = {}, {}
    for t in PAGES:
        got = links_with_coords(t)
        inside = [x for x in got if in_mumbai(x["lat"], x["lon"])]
        add = [x for x in inside if x["qid"] not in have and x["qid"] not in new]
        for x in add:
            new[x["qid"]] = {"qid": x["qid"], "state": "Maharashtra", "group": "mumbai_pilot", "sitelinks": 0,
                             "list_page": t, "label": x["title"]}
        stats[t] = {"links_with_coords": len(got), "inside_greater_mumbai": len(inside), "new": len(add)}
        print(f"  {t}: {len(got)} with coords, {len(inside)} inside Greater Mumbai, {len(add)} new", flush=True)
    lc = json.loads((P / "wp_list_candidates.json").read_text())["candidates"] if (P / "wp_list_candidates.json").exists() else []
    # state list links carry no coordinates in the saved file; re-read them from cache via their list page
    pages = sorted({c["list_page"] for c in lc if c["state"] == "Maharashtra"})
    for t in pages:
        got = links_with_coords(t)
        add = [x for x in got if in_mumbai(x["lat"], x["lon"]) and x["qid"] not in have and x["qid"] not in new]
        for x in add:
            new[x["qid"]] = {"qid": x["qid"], "state": "Maharashtra", "group": "mumbai_pilot", "sitelinks": 0,
                             "list_page": t, "label": x["title"]}
        stats[t] = {"new_inside_greater_mumbai": len(add)}
        print(f"  {t}: {len(add)} new inside Greater Mumbai", flush=True)
    keep, dropped = type_filter(list(new.values()))
    new = {c["qid"]: c for c in keep}
    (P / "mumbai_candidates.json").write_text(json.dumps({"stats": stats, "candidates": keep, "dropped_by_type": dropped}, indent=1, ensure_ascii=False))
    print(f"type filter: kept {len(keep)}, dropped {len(dropped)}")
    if "--append" in sys.argv:
        sel_path.write_text(json.dumps(base + list(new.values()), indent=0, ensure_ascii=False))
    print(f"{len(new)} new Greater Mumbai candidates" + (" (selection = earlier selection + these)" if "--append" in sys.argv else ""))
    for x in keep:
        print("   +", x["label"], "|", ", ".join(x["wd_types"])[:60])
    for x in dropped:
        print("   -", x["label"], "|", ", ".join(x["wd_types"])[:60])


if __name__ == "__main__":
    main()
