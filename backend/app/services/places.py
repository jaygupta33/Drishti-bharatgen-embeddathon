"""Place cards, details, evidence, aliases and name lookup straight from SQLite (no model calls)."""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from urllib.parse import quote

from ..db import connect
from .taxonomy import CATEGORY_LABELS, QUESTIONS

_conn = None


def db():
    global _conn
    if _conn is None:
        _conn = connect()
    return _conn


def reset_cache():
    global _conn
    _conn = None
    attributes_all.cache_clear()


def maps_link(lat, lon) -> str | None:
    if lat is None or lon is None:
        return None
    return f"https://www.google.com/maps/dir/?api=1&destination={quote(f'{lat:.6f},{lon:.6f}')}"


@lru_cache(maxsize=1)
def attributes_all() -> dict:
    out: dict[str, dict] = {}
    for r in db().execute("SELECT place_id, key, value, method, evidence FROM attributes"):
        out.setdefault(r["place_id"], {})[r["key"]] = {
            "value": None if r["value"] is None else bool(r["value"]), "method": r["method"],
            "evidence": json.loads(r["evidence"] or "{}")}
    return out


def _image(pid):
    r = db().execute("SELECT * FROM images WHERE place_id=? LIMIT 1", (pid,)).fetchone()
    return dict(r) if r else None


def card(pid: str, score: float | None = None, dist_km: float | None = None, clue_status: dict | None = None) -> dict:
    r = db().execute("SELECT * FROM places WHERE place_id=?", (pid,)).fetchone()
    if not r:
        return {"place_id": pid, "missing": True}
    ev = db().execute("SELECT kind, excerpt, url, title, license FROM sources WHERE place_id=? AND kind LIKE 'wiki%' "
                      "AND kind != 'wikidata' ORDER BY kind DESC LIMIT 1", (pid,)).fetchone()
    lms = db().execute("SELECT feature_type, name, distance_m FROM landmarks WHERE place_id=? AND feature_type NOT IN "
                       "('place_of_worship','attraction','museum','monument','coastline') ORDER BY distance_m LIMIT 3",
                       (pid,)).fetchall()
    return {
        "place_id": pid, "name": r["name"], "category": r["category"],
        "category_label": CATEGORY_LABELS.get(r["category"], r["category"]),
        "state": r["state"], "destination": (r["destination"] or "").replace("/", " › "), "lat": r["lat"], "lon": r["lon"],
        "coverage_tier": r["coverage_tier"],
        "similarity": None if score is None else round(float(score), 4),
        "distance_km": None if dist_km is None else round(float(dist_km), 1),
        "evidence": dict(ev) if ev else None,
        "nearby": [dict(x) for x in lms],
        "image": _image(pid),
        "clues": clue_status,
        "coord_approx": (r["coord_source"] or "").startswith("approx"),
        "coord_source": r["coord_source"],
        # directions only for verified coordinates, never for an approximate town-centre position
        "directions_url": None if (r["coord_source"] or "").startswith("approx") else maps_link(r["lat"], r["lon"]),
    }


def detail(pid: str) -> dict | None:
    r = db().execute("SELECT * FROM places WHERE place_id=?", (pid,)).fetchone()
    if not r:
        return None
    d = card(pid)
    d.update({
        "wikidata_id": r["wikidata_id"], "osm_id": r["osm_id"], "wikivoyage_page": r["wikivoyage_page"],
        "wikipedia_title": r["wikipedia_title"], "elevation_m": r["elevation_m"],
        "coord_source": r["coord_source"], "category_method": r["category_method"],
        "data_completeness": r["data_completeness"], "updated_at": r["updated_at"],
        "sources": [dict(x) for x in db().execute(
            "SELECT source_id, kind, url, title, section, license, attribution, revision, retrieved_at, excerpt "
            "FROM sources WHERE place_id=? ORDER BY kind", (pid,))],
        "landmarks": [dict(x) for x in db().execute(
            "SELECT feature_type, name, osm_ref, distance_m, method FROM landmarks WHERE place_id=? ORDER BY distance_m", (pid,))],
        "aliases": [dict(x) for x in db().execute(
            "SELECT text, language, kind FROM aliases WHERE place_id=? AND kind!='primary' ORDER BY language", (pid,))],
        "attributes": [{"key": q["key"], "question": q["text"], **attributes_all().get(pid, {}).get(q["key"],
                        {"value": None, "method": None, "evidence": {}})} for q in QUESTIONS],
        "images": [dict(x) for x in db().execute("SELECT * FROM images WHERE place_id=?", (pid,))],
        "embedded_text": r["embed_text"],
    })
    return d


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c) or ord(c) > 0x0900)
    return re.sub(r"\s+", " ", s.lower()).strip()


def lookup(q: str, limit: int = 10, rich_only: bool = False) -> list[dict]:
    """Deterministic exact/prefix/substring name and alias lookup (separate from semantic ranking)."""
    qf = _fold(q)
    if not qf:
        return []
    rows = db().execute(
        "SELECT a.place_id, a.text, a.language, p.coverage_tier, p.name FROM aliases a JOIN places p USING(place_id) "
        "WHERE lower(a.text) LIKE ? LIMIT 400", (f"%{q.strip().lower()}%",)).fetchall()
    best: dict[str, tuple] = {}
    for r in rows:
        if rich_only and r["coverage_tier"] != "rich":
            continue
        t = _fold(r["text"])
        rank = 0 if t == qf else 1 if t.startswith(qf) else 2
        key = (rank, len(t), r["name"])
        if r["place_id"] not in best or key < best[r["place_id"]][0]:
            best[r["place_id"]] = (key, r["text"], r["language"])
    out = []
    for pid, (key, text, lang) in sorted(best.items(), key=lambda x: x[1][0])[:limit]:
        c = card(pid)
        c["matched_name"] = text
        c["matched_language"] = lang
        from .retrieval import INDEX  # local import: retrieval does not depend on places
        # browse-only: in the dataset for lookup/browsing, but too little source text to be in the semantic index,
        # so it cannot be a Twin reference and never appears in semantic results
        c["indexed"] = bool(INDEX.loaded and pid in INDEX.pos)
        out.append(c)
    return out
