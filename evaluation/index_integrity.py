"""Index integrity and data-source audit for the live Drishti index (no model calls, read-only).

Answers "is the data indexed accurately?" with checks that can be re-run by anyone who has the database,
the index and the document-embedding cache:

  1. every searchable place has exactly one vector, and no browse-only place has one;
  2. the text each vector was made from is the text in the database now (SHA-256 per place);
  3. each vector is byte-for-byte the Param 2 embedding returned for that exact text (document cache);
  4. vectors are finite, 2048-d and unit length;
  5. every searchable place has a coordinate and at least one licensed source with a link.

It also counts where the place data comes from (sources, licences, photos, names per language), so coverage can be
reported separately from accuracy.

Usage:  .venv/bin/python evaluation/index_integrity.py
Output: evaluation/index_integrity_results.json
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.services.geo_boundary import in_mumbai  # noqa: E402
from backend.app.services.param2 import text_hash  # noqa: E402

OUT = ROOT / "evaluation" / "index_integrity_results.json"


def ro(path: Path) -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def main():
    version = (config.INDEX_DIR / "CURRENT").read_text().strip()
    vdir = config.INDEX_DIR / version
    manifest = json.loads((vdir / "manifest.json").read_text())
    vecs = np.load(vdir / "vectors.npy")
    ids = json.loads((vdir / "ids.json").read_text())

    db = ro(config.DB_PATH)
    places = {r["place_id"]: r for r in db.execute(
        "SELECT place_id, name, state, lat, lon, coverage_tier, record_kind, embed_text, embed_text_hash FROM places")}
    searchable = {p for p, r in places.items() if r["coverage_tier"] == "rich"}
    browse_only = set(places) - searchable

    checks = {}
    # 1. one vector per searchable place
    id_set = set(ids)
    checks["one_vector_per_searchable_place"] = {
        "searchable_places": len(searchable), "vectors": len(ids), "duplicate_ids": len(ids) - len(id_set),
        "searchable_without_vector": len(searchable - id_set), "vector_for_browse_only_place": len(id_set & browse_only),
        "vector_for_unknown_place": len(id_set - set(places)),
    }
    checks["one_vector_per_searchable_place"]["pass"] = (
        len(ids) == len(searchable) and id_set == searchable)

    # 2. embedded text == current database text
    text_mismatch = 0
    for pid, h in zip(ids, manifest["text_hashes"]):
        r = places.get(pid)
        if not r or not r["embed_text"] or hashlib.sha256(r["embed_text"].encode()).hexdigest() != h \
                or r["embed_text_hash"] != h:
            text_mismatch += 1
    checks["vector_text_matches_database"] = {"checked": len(ids), "mismatched": text_mismatch,
                                              "pass": text_mismatch == 0}

    # 3. vector == Param 2 output for that text (content-addressed document cache)
    cache_path = config.CACHE_DIR / "embeddings.sqlite"
    if cache_path.exists():
        cache = ro(cache_path)
        found = exact = 0
        worst = 0.0
        for k, pid in enumerate(ids):
            row = cache.execute("SELECT vec FROM emb WHERE h=?", (text_hash(places[pid]["embed_text"]),)).fetchone()
            if row is None:
                continue
            found += 1
            v = np.frombuffer(row["vec"], dtype=np.float32)
            d = float(np.max(np.abs(v - vecs[k]))) if v.shape == vecs[k].shape else float("inf")
            worst = max(worst, d)
            exact += d == 0.0
        checks["vector_equals_param2_output"] = {"checked": len(ids), "found_in_cache": found,
                                                 "byte_identical": exact, "max_abs_difference": worst,
                                                 "pass": found == len(ids) and exact == len(ids)}
    else:
        checks["vector_equals_param2_output"] = {"skipped": "document cache not present"}

    # 4. vector sanity
    norms = np.linalg.norm(vecs.astype(np.float64), axis=1)
    checks["vectors_well_formed"] = {
        "dim": int(vecs.shape[1]), "expected_dim": manifest["dim"], "finite": bool(np.isfinite(vecs).all()),
        "norm_min": round(float(norms.min()), 6), "norm_max": round(float(norms.max()), 6),
        "pass": bool(vecs.shape[1] == manifest["dim"] == 2048 and np.isfinite(vecs).all()
                     and abs(norms.min() - 1) < 1e-3 and abs(norms.max() - 1) < 1e-3)}

    # 5. coordinates and licensed sources
    lic = Counter()
    no_source = 0
    for pid in ids:
        rows = db.execute("SELECT kind, license, url FROM sources WHERE place_id=?", (pid,)).fetchall()
        ok = [r for r in rows if r["license"] and r["url"]]
        no_source += not ok
    no_coord = sum(1 for pid in ids if places[pid]["lat"] is None or places[pid]["lon"] is None)
    checks["coordinates_and_licensed_sources"] = {"searchable_without_coordinates": no_coord,
                                                  "searchable_without_licensed_source": no_source,
                                                  "pass": no_coord == 0 and no_source == 0}

    # Data sources and coverage (reported separately from accuracy)
    for r in db.execute("SELECT kind, license, COUNT(*) n, COUNT(DISTINCT place_id) p FROM sources GROUP BY 1, 2"):
        lic[(r["kind"], r["license"])] = (r["n"], r["p"])
    lat = np.array([places[p]["lat"] for p in ids], float)
    lon = np.array([places[p]["lon"] for p in ids], float)
    mumbai_mask = in_mumbai(lat, lon)
    coverage = {
        "places_total": len(places), "searchable": len(searchable), "browse_only": len(browse_only),
        "searchable_by_state": dict(Counter(places[p]["state"] for p in ids).most_common()),
        "searchable_by_kind": dict(Counter(places[p]["record_kind"] or "place" for p in ids).most_common()),
        "searchable_in_greater_mumbai": int(mumbai_mask.sum()),
        "sources_by_kind_and_license": [{"kind": k, "license": l, "rows": n, "places": p}
                                        for (k, l), (n, p) in sorted(lic.items(), key=lambda x: -x[1][0])],
        "places_with_licensed_photo": db.execute("SELECT COUNT(DISTINCT place_id) FROM images").fetchone()[0],
        "names_by_language_top": dict(db.execute(
            "SELECT language, COUNT(DISTINCT place_id) FROM aliases WHERE language IS NOT NULL AND language != '' "
            "GROUP BY 1 ORDER BY 2 DESC LIMIT 30").fetchall()),
    }

    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "index_version": version,
           "model": manifest["model"], "model_calls_made": 0,
           "all_checks_pass": all(c.get("pass", True) for c in checks.values()),
           "checks": checks, "coverage": coverage}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "coverage"}, indent=1))
    print("searchable by state:", coverage["searchable_by_state"])


if __name__ == "__main__":
    main()
