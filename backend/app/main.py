"""Drishti API. The only model call path is services.param2 (BharatGen Param 2 Embedding)."""
from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from . import config
from .services import locations, places, refinement, sessions
from .services.input_check import MESSAGE as UNCLEAR_MESSAGE, check_query
from .services.param2 import InputTooLong, Param2Unavailable, get_client
from .services.retrieval import INDEX, Filters, IndexUnavailable, calibration, result_state
from .services.taxonomy import CATEGORY_LABELS, QUESTIONS

app = FastAPI(title="Drishti API", version="0.4.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

POOL_SIZE = 200  # Recall pool, chosen on DEV splits only: target inclusion web-dev 0.25/0.50/0.88, seed-dev 0.92/0.92/1.00 for 50/100/200
_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(request: Request, per_min: int = 30):
    ip = request.client.host if request.client else "?"
    q, now = _hits[ip], time.time()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= per_min:
        raise HTTPException(429, {"code": "rate_limited", "message": "Too many searches; please wait a minute."})
    q.append(now)


@app.exception_handler(Param2Unavailable)
async def _p2(_, e: Param2Unavailable):
    return JSONResponse(status_code=503, content={"detail": {"code": "param2_unavailable", "message": str(e) +
                        " Semantic search needs live Param 2 access; no other model is used as a fallback."}})


@app.exception_handler(InputTooLong)
async def _too_long(_, e: InputTooLong):
    return JSONResponse(status_code=413, content={"detail": {
        "code": "input_too_long", "tokens": e.tokens, "limit": e.limit,
        "message": f"This description reaches Param 2's {e.limit}-token input limit, so part of it would be ignored. "
                   "Please shorten it (keep the most distinctive details) and search again."}})


@app.exception_handler(IndexUnavailable)
async def _ix(_, e: IndexUnavailable):
    return JSONResponse(status_code=503, content={"detail": {"code": "index_unavailable", "message": str(e)}})


# ---------------- schemas ----------------
class Origin(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class BBox(BaseModel):
    south: float = Field(ge=-90, le=90)
    west: float = Field(ge=-180, le=180)
    north: float = Field(ge=-90, le=90)
    east: float = Field(ge=-180, le=180)

    @model_validator(mode="after")
    def ordered(self):
        if self.south >= self.north or self.west >= self.east:
            raise ValueError("bbox must have south < north and west < east")
        return self


class FilterIn(BaseModel):
    origin: Origin | None = None
    origin_place_id: str | None = None
    radius_km: float | None = Field(default=None, gt=0, le=3000)
    categories: list[str] | None = Field(default=None, max_length=30)
    states: list[str] | None = Field(default=None, max_length=40)
    kinds: list[Literal["destination", "place", "activity", "area"]] | None = Field(default=None, max_length=4)
    bbox: BBox | None = None
    scope: Literal["mumbai", "all"] = "all"  # Mumbai pilot = verified Greater Mumbai boundary (an eligibility filter)
    neighbourhoods: list[str] | None = Field(default=None, max_length=20)


class QueryIn(BaseModel):
    query: str = Field(min_length=2, max_length=config.MAX_QUERY_CHARS)
    filters: FilterIn = FilterIn()
    top_k: int = Field(default=10, ge=1, le=config.MAX_TOP_K)
    lang: str = "en"
    force: bool = False  # "show closest places anyway" after an unclear-input message

    @field_validator("query")
    @classmethod
    def strip(cls, v):
        v = v.strip()
        if len(v) < 2:
            raise ValueError("query too short")
        return v


class Answer(BaseModel):
    key: str
    answer: Literal["yes", "no", "unknown"]
    strict: bool = False


class RecallIn(QueryIn):
    query: str = Field(min_length=2, max_length=config.MAX_RECALL_CHARS)  # Long Memory Search
    pool_size: Literal[50, 100, 200] | None = None
    region: str | None = None
    region_certainty: Literal["sure", "unsure"] = "unsure"


class RefineIn(BaseModel):
    session_id: str
    answers: list[Answer] = Field(default_factory=list, max_length=20)
    view: Literal["global", "region"] = "global"
    top_k: int = Field(default=10, ge=1, le=config.MAX_TOP_K)
    lang: str = "en"


class SimilarIn(BaseModel):
    place_id: str
    filters: FilterIn = FilterIn()
    same_category: bool = False
    top_k: int = Field(default=10, ge=1, le=config.MAX_TOP_K)


class FeedbackIn(BaseModel):
    mode: Literal["recall", "discover", "twin"]
    place_id: str | None = None
    verdict: Literal["this_is_the_place", "not_found", "wrong_result"]


# ---------------- helpers ----------------
def _feature(name: str):
    if not config.FEATURES.get(name, False):
        raise HTTPException(403, {"code": "feature_disabled", "message": f"The '{name}' feature is turned off on this server."})


def to_filters(f: FilterIn) -> Filters:
    origin = (f.origin.lat, f.origin.lon) if f.origin else None
    if f.origin_place_id:
        c = places.card(f.origin_place_id)
        if c.get("missing"):
            raise HTTPException(400, {"code": "bad_origin", "message": "Unknown origin place."})
        origin = (c["lat"], c["lon"])
    if f.radius_km and not origin:
        raise HTTPException(400, {"code": "radius_without_origin", "message": "A radius needs an origin (your location or a known place)."})
    bbox = (f.bbox.south, f.bbox.west, f.bbox.north, f.bbox.east) if f.bbox else None
    return Filters(origin=origin, radius_km=f.radius_km, categories=f.categories, states=f.states,
                   kinds=f.kinds or None, bbox=bbox, scope=None if f.scope == "all" else f.scope,
                   neighbourhoods=f.neighbourhoods or None)


def ranked_cards(scores, mask, dist, top_k, answers=None):
    idx = INDEX.rank(scores, mask, top_k)
    out = []
    for i in idx:
        pid = INDEX.ids[i]
        out.append(places.card(pid, float(scores[i]), None if dist is None else float(dist[i]),
                               refinement.clue_status(pid, answers) if answers else None))
    return out


# ---------------- routes ----------------
@app.get("/api/health")
def health():
    INDEX.load() if not INDEX.loaded else None
    c = get_client()
    return {"index": {"loaded": INDEX.loaded, "version": INDEX.version, "error": INDEX.error,
                      "vectors": len(INDEX.ids) if INDEX.loaded else 0},
            "param2": {"configured": c.configured, "model": c.model, "last_call": c.last_status},
            "calibrated": bool((calibration() or {}).get("reliable")),
            "features": config.FEATURES,
            "recall_limits": {"max_chars": config.MAX_RECALL_CHARS, "max_tokens": config.PARAM2_MAX_INPUT_TOKENS},
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds")}


@app.get("/api/coverage")
def coverage():
    db = places.db()
    tiers = {r[0]: r[1] for r in db.execute("SELECT coverage_tier, count(*) FROM places GROUP BY 1")}
    states = [dict(r) for r in db.execute(
        "SELECT state, count(*) AS places, sum(coverage_tier='rich') AS rich FROM places GROUP BY state ORDER BY places DESC")]
    cats = [dict(r) for r in db.execute(
        "SELECT category, count(*) AS places FROM places WHERE coverage_tier='rich' GROUP BY category ORDER BY places DESC")]
    for c in cats:
        c["label"] = CATEGORY_LABELS.get(c["category"], c["category"])
    sources = [dict(r) for r in db.execute(
        "SELECT kind, license, attribution, count(*) AS records FROM sources GROUP BY kind, license, attribution")]
    built = db.execute("SELECT value FROM meta WHERE key='built_at'").fetchone()
    imgs = db.execute("SELECT count(DISTINCT place_id) FROM images").fetchone()[0]
    with_lm = db.execute("SELECT count(DISTINCT place_id) FROM landmarks").fetchone()[0]
    return {"total_places": sum(tiers.values()), "tiers": tiers,
            "indexed_vectors": len(INDEX.ids) if (INDEX.loaded or INDEX.load() or INDEX.loaded) else 0,
            "index_version": INDEX.version,
            "states": states, "categories": cats, "sources": sources, "places_with_licensed_image": imgs,
            "places_with_mapped_nearby_features": with_lm, "built_at": built[0] if built else None,
            "calibration": calibration(), "mumbai": mumbai_coverage(db)}


def mumbai_coverage(db):
    """Actual counts inside the verified Greater Mumbai boundary (OSM relation 7888990)."""
    from .services.geo_boundary import available, in_mumbai
    if not available():
        return None
    rows = db.execute("SELECT place_id, lat, lon, coverage_tier, category, destination, coord_source FROM places "
                      "WHERE lat BETWEEN 18.8 AND 19.4 AND lon BETWEEN 72.7 AND 73.1").fetchall()
    rows = [r for r in rows if in_mumbai(r["lat"], r["lon"])]
    searchable = set(INDEX.ids) if INDEX.loaded else set()
    s_rows = [r for r in rows if r["place_id"] in searchable]
    cnt = lambda key, rs: sorted(((k, sum(1 for r in rs if r[key] == k)) for k in {r[key] for r in rs}), key=lambda x: -x[1])  # noqa: E731
    return {"boundary": "Greater Mumbai (Municipal Corporation of Greater Mumbai), OpenStreetMap relation 7888990",
            "total_places": len(rows), "searchable": len(s_rows),
            "browse_only": len(rows) - len(s_rows),
            "approximate_coordinates": sum(1 for r in rows if (r["coord_source"] or "").startswith("approx")),
            "centre": [19.076, 72.8777], "bounds": [[18.892, 72.776], [19.269, 72.982]],
            "neighbourhoods": [{"name": k, "searchable": v} for k, v in cnt("destination", s_rows) if k and k.startswith("Mumbai/")],
            "categories": [{"category": k, "label": CATEGORY_LABELS.get(k, k), "searchable": v} for k, v in cnt("category", s_rows)]}


@app.get("/api/questions")
def questions(lang: str = "en"):
    return [{"key": q["key"], "text": q["text"].get(lang) or q["text"]["en"]} for q in QUESTIONS]


@app.get("/api/places")
def list_places(q: str = "", limit: int = 10, rich_only: bool = False):
    limit = max(1, min(limit, 50))
    if q.strip():
        return {"results": places.lookup(q[:100], limit, rich_only)}
    rows = places.db().execute("SELECT place_id FROM places ORDER BY name LIMIT ?", (limit,)).fetchall()
    return {"results": [places.card(r[0]) for r in rows]}


@app.get("/api/browse")
def browse(scope: Literal["mumbai", "all"] = "mumbai", category: str = "", limit: int = 120):
    """Browse searchable places in a scope, for the start screen. No model call and no relevance ranking:
    places with a licensed photo come first, then alphabetical order."""
    limit = max(1, min(limit, 250))
    INDEX.load() if not INDEX.loaded else None
    db = places.db()
    rows = db.execute("SELECT p.place_id, p.name, p.lat, p.lon, p.category, "
                      "EXISTS(SELECT 1 FROM images i WHERE i.place_id=p.place_id) AS has_img FROM places p "
                      "WHERE p.coverage_tier='rich' AND p.record_kind IN ('place','destination') "
                      + ("AND p.category=? " if category else ""), ((category,) if category else ())).fetchall()
    rows = [r for r in rows if INDEX.loaded and r["place_id"] in INDEX.pos]
    if scope == "mumbai":
        from .services.geo_boundary import in_mumbai
        rows = [r for r in rows if in_mumbai(r["lat"], r["lon"])]
    rows.sort(key=lambda r: (-r["has_img"], r["name"].lower(), r["place_id"]))
    return {"total": len(rows), "order": "photo first, then A to Z (not a relevance ranking)",
            "results": [places.card(r["place_id"]) for r in rows[:limit]]}


@app.get("/api/places/{pid}")
def place(pid: str):
    d = places.detail(pid)
    if not d:
        raise HTTPException(404, {"code": "not_found", "message": "No such place."})
    d["indexed"] = INDEX.loaded and pid in INDEX.pos
    return d


def _best_anywhere(scores) -> float:
    """Best score over places + towns in every region: independent of the user's filters, so the floor means the same
    thing whatever scope is selected. Used only to decide whether to show results at all, never to rank."""
    m, _ = INDEX.eligible(Filters(kinds=["place", "destination"], scope="all"))
    return float(np.max(np.where(m, scores, -1.0))) if m.any() else 1.0


def _unclear(reason: str, mask, recall: bool = False) -> dict:
    out = {"results": [], "state": "unclear_input", "reason": reason, "message": UNCLEAR_MESSAGE, "calibrated": False,
           "eligible_count": int(mask.sum()), "indexed_count": len(INDEX.ids), "detected_locations": [],
           "distance_note": None}
    if recall:
        out.update({"session_id": "", "view": "global", "pool_size": 0, "remaining": 0, "removed_by_strict_clues": 0,
                    "region": None, "region_certainty": None, "region_indexed_count": None, "next_questions": []})
    return out


@app.post("/api/search/discover")
def discover(body: QueryIn, request: Request):
    rate_limit(request)
    INDEX.require()
    f = to_filters(body.filters)
    mask, dist = INDEX.eligible(f)
    reason = None if body.force else check_query(body.query)
    if reason:
        return _unclear(reason, mask)
    t0 = time.perf_counter()
    q = get_client().embed_query(body.query, purpose="query_discover", instruction=config.PARAM2_QUERY_INSTRUCTION)
    t1 = time.perf_counter()
    scores = INDEX.scores(q)
    if not body.force and _best_anywhere(scores) < config.NONSENSE_FLOOR:
        return _unclear("low_similarity", mask)
    res = ranked_cards(scores, mask, dist, body.top_k)
    return {"results": res, "eligible_count": int(mask.sum()), "indexed_count": len(INDEX.ids),
            "detected_locations": locations.detect(body.query) if config.FEATURES["location_detection"] else [],
            **result_state(res[0]["similarity"] if res else None),
            "timing_ms": {"embed": round((t1 - t0) * 1000), "rank": round((time.perf_counter() - t1) * 1000)},
            "distance_note": "Straight-line distance, not road distance." if f.origin else None}


def _recall_view(sess, answers, view, top_k, lang):
    meta = sess["meta"]
    scores = sess["scores"]
    f = Filters(origin=meta.get("origin"), radius_km=meta.get("radius_km"), categories=meta.get("categories"),
                states=meta.get("states"), kinds=meta.get("kinds"), bbox=meta.get("bbox"),
                scope=meta.get("scope"), neighbourhoods=meta.get("neighbourhoods"))
    if view == "region" and meta.get("region"):
        f.states = [meta["region"]]
    region_filters = (Filters(states=[meta["region"]], kinds=meta.get("kinds"), scope=meta.get("scope"),
                              neighbourhoods=meta.get("neighbourhoods")) if meta.get("region") else None)
    mask, dist = INDEX.eligible(f)
    pool_idx = INDEX.rank(scores, mask, meta.get("pool_size") or POOL_SIZE)
    pool = [INDEX.ids[i] for i in pool_idx]
    kept, removed = refinement.apply(pool, [a.model_dump() if hasattr(a, "model_dump") else a for a in answers])
    ans = [a.model_dump() if hasattr(a, "model_dump") else a for a in answers]
    keep_set = set(kept)
    cards = []
    contradictions_top = 0
    for i in pool_idx:
        pid = INDEX.ids[i]
        if pid not in keep_set:
            continue
        cs = refinement.clue_status(pid, ans)
        if not cards:
            contradictions_top = len(cs["contradicted"])
        cards.append(places.card(pid, float(scores[i]), None if dist is None else float(dist[i]), cs))
        if len(cards) >= top_k:
            break
    answered = {a["key"] for a in ans}
    region_count = None
    if meta.get("region"):
        rmask, _ = INDEX.eligible(region_filters)
        region_count = int(rmask.sum())
    return {"session_id": None, "results": cards, "view": view,
            "pool_size": len(pool), "remaining": len(kept), "removed_by_strict_clues": len(removed),
            "eligible_count": int(mask.sum()), "indexed_count": len(INDEX.ids),
            "region": meta.get("region"), "region_certainty": meta.get("region_certainty"),
            "region_indexed_count": region_count,
            "next_questions": refinement.next_questions(kept, answered, lang) if config.FEATURES["refinement"] else [],
            **result_state(cards[0]["similarity"] if cards else None, contradictions_top)}


@app.post("/api/search/recall")
def recall(body: RecallIn, request: Request):
    rate_limit(request)
    INDEX.require()
    f = to_filters(body.filters)
    reason = None if body.force else check_query(body.query)
    if reason:
        return _unclear(reason, INDEX.eligible(f)[0], recall=True)
    q, n_tokens = get_client().embed_query_checked(body.query, purpose="query_recall",
                                                   instruction=config.PARAM2_QUERY_INSTRUCTION)
    if not body.force and _best_anywhere(INDEX.scores(q)) < config.NONSENSE_FLOOR:
        return _unclear("low_similarity", INDEX.eligible(f)[0], recall=True)
    meta = {"origin": f.origin, "radius_km": f.radius_km, "categories": f.categories, "states": f.states,
            "kinds": f.kinds, "bbox": f.bbox, "scope": f.scope, "neighbourhoods": f.neighbourhoods,
            "pool_size": body.pool_size,
            "region": body.region, "region_certainty": body.region_certainty}
    sid = sessions.create(q, meta)
    sess = sessions.get(sid)
    sess["scores"] = INDEX.scores(q)
    view = "region" if (body.region and body.region_certainty == "sure") else "global"
    out = _recall_view(sess, [], view, body.top_k, body.lang)
    out["session_id"] = sid
    out["input_tokens"] = {"used": n_tokens, "limit": config.PARAM2_MAX_INPUT_TOKENS}
    out["detected_locations"] = locations.detect(body.query) if config.FEATURES["location_detection"] else []
    return out


@app.post("/api/search/refine")
def refine(body: RefineIn):
    if body.answers:
        _feature("refinement")
    sess = sessions.get(body.session_id)
    if not sess:
        raise HTTPException(410, {"code": "session_expired", "message": "This recall session expired. Please search again."})
    out = _recall_view(sess, body.answers, body.view, body.top_k, body.lang)
    out["session_id"] = body.session_id
    return out


@app.post("/api/search/similar")
def similar(body: SimilarIn):
    _feature("twin")
    INDEX.require()
    ref = places.card(body.place_id)
    if ref.get("missing"):
        raise HTTPException(404, {"code": "not_found", "message": "Reference place not found."})
    v = INDEX.vector_of(body.place_id)
    if v is None:
        raise HTTPException(422, {"code": "reference_not_indexed",
                                  "message": "This place has too little source text to be in the semantic index."})
    f = to_filters(body.filters)
    if body.same_category:
        f.categories = [ref["category"]]
    f.exclude_ids = [body.place_id]
    mask, dist = INDEX.eligible(f)
    scores = INDEX.scores(v)  # stored Param 2 document vector; no model call (API has no separate query mode)
    res = ranked_cards(scores, mask, dist, body.top_k)
    return {"reference": ref, "results": res, "eligible_count": int(mask.sum()),
            "note": "Similarity compares the source descriptions of indexed places. It does not prove similar cost, access, climate or crowds.",
            "distance_note": "Straight-line distance, not road distance." if f.origin else None}


@app.post("/api/compare")
def compare(a: str, b: str):
    _feature("twin")
    INDEX.require()
    va, vb = INDEX.vector_of(a), INDEX.vector_of(b)
    if va is None or vb is None:
        raise HTTPException(422, {"code": "not_indexed", "message": "Both places must be in the semantic index."})
    return {"a": places.card(a), "b": places.card(b), "whole_place_cosine": round(float(va @ vb), 4),
            "note": "Raw cosine similarity of whole-place descriptions; not a percentage match."}


@app.post("/api/feedback")
def feedback(body: FeedbackIn, request: Request):
    rate_limit(request, per_min=10)
    db = places.db()
    db.execute("INSERT INTO feedback (ts, mode, place_id, verdict) VALUES (?,?,?,?)",
               (datetime.now(timezone.utc).isoformat(timespec="seconds"), body.mode, body.place_id, body.verdict))
    db.commit()
    return {"ok": True, "note": "Recorded anonymously without your query text. It does not change the index."}


@app.get("/api/audit/model-calls")
def audit():
    db = places.db()
    rows = [dict(r) for r in db.execute(
        "SELECT purpose, status, count(*) AS calls, sum(text_count) AS texts, sum(prompt_tokens) AS tokens, "
        "round(avg(latency_ms)) AS avg_latency_ms FROM model_calls GROUP BY purpose, status ORDER BY purpose")]
    return {"model": config.PARAM2_MODEL_ID, "endpoint": "/embeddings", "summary": rows,
            "note": "Logged without raw text. Param 2 Embedding is the only model Drishti calls."}


@app.post("/api/admin/reload")
def reload(request: Request):
    if request.client and request.client.host not in ("127.0.0.1", "::1", "localhost"):
        raise HTTPException(403, "local only")
    places.reset_cache()
    locations.GAZ.reset()
    INDEX.load()
    return {"loaded": INDEX.loaded, "version": INDEX.version, "error": INDEX.error}


# --------------- static frontend (production build) ---------------
if config.FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=config.FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, {"code": "not_found", "message": "Unknown API route."})
        f = config.FRONTEND_DIST / path
        if path and f.is_file() and config.FRONTEND_DIST in f.resolve().parents:
            return FileResponse(f)
        # The HTML shell must not be cached: it names the hashed asset bundle.
        return FileResponse(config.FRONTEND_DIST / "index.html",
                            headers={"Cache-Control": "no-cache"})
