"""OpenStreetMap context features via bounded Overpass queries (ODbL, (c) OpenStreetMap contributors).

Grid cells (0.1 deg) covering candidate places, padded by ~2.5 km, one query per cell,
sequential with a 5 s minimum interval. Each cell response is cached -> resumable.
Output: data/processed/osm_features.jsonl (deduplicated by OSM type/id).
"""
from __future__ import annotations

import math

from common import config, fetch_json, read_jsonl, write_jsonl

OVERPASS = "https://overpass-api.de/api/interpreter"
CELL = 0.1
PAD = 0.025

QUERY = """[out:json][timeout:120];
(
  nwr["natural"~"^(water|waterfall|peak|beach|cave_entrance|cliff|bay)$"]["name"]({b});
  node["natural"="peak"]({b});
  way["natural"="coastline"]({b});
  nwr["waterway"~"^(river|waterfall)$"]["name"]({b});
  nwr["historic"~"^(fort|castle|monument|ruins|memorial)$"]["name"]({b});
  node["railway"="station"]["name"]({b});
  nwr["leisure"~"^(park|nature_reserve|garden)$"]["name"]({b});
  nwr["tourism"~"^(viewpoint|attraction|museum)$"]["name"]({b});
  nwr["amenity"="place_of_worship"]["name"]({b});
  nwr["boundary"="protected_area"]["name"]({b});
)->.a;
.a out tags geom;
(nwr["landuse"="forest"]({b}); nwr["natural"="wood"]({b});)->.f;
.f out tags center;
"""


def feature_type(tags: dict) -> str | None:
    n, w, h = tags.get("natural"), tags.get("waterway"), tags.get("historic")
    if n == "waterfall" or w == "waterfall":
        return "waterfall"
    if w == "river":
        return "river"
    if n == "water":
        return "lake" if tags.get("water") in (None, "lake", "reservoir", "pond", "lagoon") else "water"
    if n in ("peak", "beach", "cliff", "bay"):
        return n
    if n == "coastline":
        return "coastline"
    if n == "cave_entrance":
        return "cave"
    if h in ("fort", "castle"):
        return "fort"
    if h:
        return "monument"
    if tags.get("railway") == "station":
        return "railway_station"
    if tags.get("landuse") == "forest" or n == "wood":
        return "forest"
    if tags.get("leisure") in ("nature_reserve",) or tags.get("boundary") == "protected_area":
        return "protected_area"
    if tags.get("leisure") in ("park", "garden"):
        return "park"
    if tags.get("tourism") == "viewpoint":
        return "viewpoint"
    if tags.get("tourism") == "museum":
        return "museum"
    if tags.get("amenity") == "place_of_worship":
        return "place_of_worship"
    if tags.get("tourism") == "attraction":
        return "attraction"
    return None


def run(points_path=None, limit_cells: int | None = None):
    pts = read_jsonl(points_path or (config.PROCESSED_DIR / "candidate_points.jsonl"))
    cells = sorted({(math.floor(p["lat"] / CELL), math.floor(p["lon"] / CELL)) for p in pts})
    if limit_cells:
        cells = cells[:limit_cells]
    print(f"{len(pts)} points -> {len(cells)} Overpass cells")
    feats = {}
    failed = 0
    for k, (ci, cj) in enumerate(cells):
        s, w = ci * CELL - PAD, cj * CELL - PAD
        n, e = (ci + 1) * CELL + PAD, (cj + 1) * CELL + PAD
        b = f"{s:.4f},{w:.4f},{n:.4f},{e:.4f}"
        try:
            payload, ts = fetch_json("osm_overpass", OVERPASS, data={"data": QUERY.replace("{b}", b)}, method="POST")
        except RuntimeError as ex:
            failed += 1
            print(f"  cell {b} failed: {ex}")
            continue
        for el in payload.get("elements", []):
            tags = el.get("tags", {})
            ft = feature_type(tags)
            if not ft:
                continue
            key = f"{el['type']}/{el['id']}"
            if key in feats:
                continue
            geom = None
            if el["type"] == "node":
                geom = {"type": "point", "coords": [[el["lat"], el["lon"]]]}
            elif "center" in el:
                geom = {"type": "point", "coords": [[el["center"]["lat"], el["center"]["lon"]]]}
            elif "geometry" in el:
                c = [[g["lat"], g["lon"]] for g in el["geometry"] if g]
                closed = len(c) > 3 and c[0] == c[-1]
                geom = {"type": "polygon" if closed else "line", "coords": c}
            elif "members" in el:
                parts = [[[g["lat"], g["lon"]] for g in m.get("geometry", []) if g]
                         for m in el["members"] if m.get("geometry")]
                geom = {"type": "multiline", "parts": [p for p in parts if p]}
            if not geom:
                continue
            names = {k2: v for k2, v in tags.items()
                     if k2 in ("name", "alt_name", "loc_name", "old_name", "official_name") or k2.startswith("name:")}
            feats[key] = {"osm_ref": key, "type": ft, "names": names, "geom": geom,
                          "tags": {k2: tags[k2] for k2 in ("wikidata", "wikipedia", "religion", "ele", "natural",
                                                           "historic", "tourism", "leisure", "amenity", "water")
                                   if k2 in tags},
                          "retrieved_at": ts}
        if (k + 1) % 10 == 0:
            print(f"  cells {k + 1}/{len(cells)}  features {len(feats)}", flush=True)
    write_jsonl(config.PROCESSED_DIR / "osm_features.jsonl", feats.values())
    print(f"{len(feats)} OSM features; {failed} failed cells")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit-cells", type=int)
    run(limit_cells=ap.parse_args().limit_cells)
