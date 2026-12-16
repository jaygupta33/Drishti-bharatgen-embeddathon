"""OpenStreetMap context features via bounded Overpass queries (ODbL, (c) OpenStreetMap contributors).

Grid cells (0.1 deg) covering candidate places, padded by ~2.5 km, one query per cell,
sequential with a 5 s minimum interval. Each cell response is cached -> resumable.
Output: data/processed/osm_features.jsonl (deduplicated by OSM type/id).
"""
from __future__ import annotations

import fcntl
import glob
import json
import math
import re
import time
from contextlib import contextmanager

from common import config, fetch_json, now_iso, read_jsonl, write_jsonl

OVERPASS_ENDPOINTS = ["https://maps.mail.ru/osm/tools/overpass/api/interpreter",  # public mirror, worked reliably on 2026-12-16
                      "https://overpass-api.de/api/interpreter"]
CELL = 0.1
PAD = 0.025

QUERY = """[out:json][timeout:90];
(
  nwr["natural"~"^(water|waterfall|peak|beach|cave_entrance|cliff|bay)$"]["name"]({b});
  node["natural"="peak"]({b});
  way["natural"="coastline"]({b});
  nwr["waterway"~"^(river|waterfall)$"]["name"]({b});
  nwr["historic"~"^(fort|castle|monument|ruins|memorial)$"]["name"]({b});
  node["railway"="station"]["name"]({b});
  nwr["leisure"~"^(park|nature_reserve|garden)$"]["name"]({b});
  nwr["tourism"~"^(viewpoint|museum)$"]["name"]({b});
  nwr["boundary"="protected_area"]["name"]({b});
)->.a;
.a out tags geom({b});
(nwr["landuse"="forest"]({b}); nwr["natural"="wood"]({b});)->.f;
.f out tags center;
"""
# Lighter than the first version (no named places of worship / generic attractions) and geometry is
# clipped to the cell, because public Overpass servers were at capacity on 2026-12-16.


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


FEATURES_PATH = config.PROCESSED_DIR / "osm_features.jsonl"
STATUS_PATH = config.PROCESSED_DIR / "osm_cells_status.json"
LOCK_PATH = config.PROCESSED_DIR / ".osm_build.lock"
_BBOX_RX = re.compile(r"\((-?\d+\.\d+),(-?\d+\.\d+),(-?\d+\.\d+),(-?\d+\.\d+)\)")


def cells_for_points(points_path=None):
    pts = read_jsonl(points_path or (config.PROCESSED_DIR / "candidate_points.jsonl"))
    return sorted({(math.floor(p["lat"] / CELL), math.floor(p["lon"] / CELL)) for p in pts})


def cell_bbox(ci: int, cj: int) -> str:
    s, w = ci * CELL - PAD, cj * CELL - PAD
    n, e = (ci + 1) * CELL + PAD, (cj + 1) * CELL + PAD
    return f"{s:.4f},{w:.4f},{n:.4f},{e:.4f}"


def parse_elements(payload: dict, ts: str, feats: dict) -> int:
    """Add typed, named features from one Overpass payload to feats (dedup by OSM type/id). Returns new count."""
    added = 0
    for el in payload.get("elements", []):
        tags = el.get("tags", {})
        ft = feature_type(tags)
        if not ft:
            continue
        key = f"{el['type']}/{el['id']}"
        if key in feats:
            continue
        geom = None
        if el["type"] == "node" and "lat" in el:
            geom = {"type": "point", "coords": [[el["lat"], el["lon"]]]}
        elif "center" in el:
            geom = {"type": "point", "coords": [[el["center"]["lat"], el["center"]["lon"]]]}
        elif "geometry" in el:
            c = [[g["lat"], g["lon"]] for g in el["geometry"] if g]
            closed = len(c) > 3 and c[0] == c[-1]
            geom = {"type": "polygon" if closed else "line", "coords": c} if c else None
        elif "members" in el:
            parts = [[[g["lat"], g["lon"]] for g in m.get("geometry", []) if g]
                     for m in el["members"] if m.get("geometry")]
            parts = [p for p in parts if p]
            geom = {"type": "multiline", "parts": parts} if parts else None
        if not geom:
            continue
        names = {k2: v for k2, v in tags.items()
                 if k2 in ("name", "alt_name", "loc_name", "old_name", "official_name") or k2.startswith("name:")}
        feats[key] = {"osm_ref": key, "type": ft, "names": names, "geom": geom,
                      "tags": {k2: tags[k2] for k2 in ("wikidata", "wikipedia", "religion", "ele", "natural",
                                                       "historic", "tourism", "leisure", "amenity", "water")
                               if k2 in tags},
                      "retrieved_at": ts}
        added += 1
    return added


def validate_payload(payload) -> str | None:
    """None if the Overpass response is complete; otherwise the reason it is unusable."""
    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
        return "not an Overpass JSON object"
    remark = str(payload.get("remark", ""))
    if "error" in remark.lower() or "timed out" in remark.lower():
        return "server remark: " + remark[:120]  # Overpass returns HTTP 200 with partial data on runtime errors
    return None


@contextmanager
def build_lock():
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK_PATH, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)  # serialises concurrent builds; released on close
        yield


def build_from_cache(points_path=None) -> dict:
    """Assemble osm_features.jsonl from every valid cached Overpass cell response (any query version).

    Never makes a network request. Writes features and a per-cell status file atomically.
    """
    cells = cells_for_points(points_path)
    wanted = {cell_bbox(ci, cj): (ci, cj) for ci, cj in cells}
    feats: dict = {}
    done: dict = {}
    bad: dict = {}
    for path in sorted(glob.glob(str(config.RAW_DIR / "osm_overpass" / "*.json"))):
        try:
            rec = json.loads(open(path).read())
            key = json.loads(rec["key"])
            q = (key.get("d") or {}).get("data", "")
        except (ValueError, KeyError, TypeError, OSError):
            bad[path] = "unreadable or partially written cache file"
            continue
        m = _BBOX_RX.search(q)
        if not m:
            bad[path] = "no bbox in cached query"
            continue
        b = ",".join(m.groups())
        why = validate_payload(rec.get("payload"))
        if why:
            bad[b] = why
            continue
        n = parse_elements(rec["payload"], rec.get("retrieved_at", ""), feats)
        if b in wanted:
            done[b] = done.get(b, 0) + n
    failed_keys = set()
    fp = config.RAW_DIR / "failed_osm_overpass.jsonl"
    if fp.exists():
        for line in open(fp):
            try:
                m = _BBOX_RX.search(json.loads(line)["key"])
            except (ValueError, KeyError):
                continue
            if m:
                failed_keys.add(",".join(m.groups()))
    status = {"built_at": now_iso(), "cells_total": len(wanted), "cells_completed": sum(1 for b in wanted if b in done),
              "cells_failed_not_cached": sorted(b for b in wanted if b not in done and b in failed_keys),
              "cells_pending": sorted(b for b in wanted if b not in done and b not in failed_keys),
              "invalid_cache_entries": bad, "features": len(feats),
              "by_type": {}}
    for f in feats.values():
        status["by_type"][f["type"]] = status["by_type"].get(f["type"], 0) + 1
    with build_lock():
        write_jsonl(FEATURES_PATH, feats.values())
        tmp = STATUS_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(status, indent=1, ensure_ascii=False))
        tmp.replace(STATUS_PATH)
    print(f"build-from-cache: {status['features']} features from {status['cells_completed']}/{status['cells_total']} cells; "
          f"{len(status['cells_failed_not_cached'])} failed, {len(status['cells_pending'])} pending, {len(bad)} invalid cache entries")
    return status


def run(points_path=None, limit_cells: int | None = None, passes: int = 1, pause_s: int = 600):
    cells = cells_for_points(points_path)
    if limit_cells:
        cells = cells[:limit_cells]
    print(f"{len(cells)} Overpass cells")
    for p in range(passes):
        failed = _one_pass(cells)
        build_from_cache(points_path)  # publish everything cached so far after every pass
        print(f"pass {p + 1}: {failed} failed cells of {len(cells)}", flush=True)
        if failed == 0:
            break
        time.sleep(pause_s)


def _one_pass(cells, publish_every: int = 25):
    """Fetches uncached cells (cached ones return instantly). Publishes a partial build every N new fetches."""
    failed = fetched = 0
    for k, (ci, cj) in enumerate(cells):
        b = cell_bbox(ci, cj)
        ok = False
        for ep in OVERPASS_ENDPOINTS:
            try:
                payload, _ = fetch_json("osm_overpass", ep, data={"data": QUERY.replace("{b}", b)}, method="POST", max_retries=3)
                ok = validate_payload(payload) is None
                if ok:
                    break
            except RuntimeError as ex:
                print(f"  cell {b} failed on {ep}: {ex}")
        if not ok:
            failed += 1
            continue
        fetched += 1
        if fetched % publish_every == 0:
            build_from_cache()
        if (k + 1) % 10 == 0:
            print(f"  cells {k + 1}/{len(cells)}  failed {failed}", flush=True)
    return failed


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit-cells", type=int)
    ap.add_argument("--passes", type=int, default=1)
    ap.add_argument("--pause", type=int, default=600)
    ap.add_argument("--build-from-cache", action="store_true",
                    help="no network: assemble osm_features.jsonl from valid cached cell responses and exit")
    a = ap.parse_args()
    if a.build_from_cache:
        build_from_cache()
    else:
        run(limit_cells=a.limit_cells, passes=a.passes, pause_s=a.pause)
