"""Tests for the final-phase features. Deterministic; no network, no model calls.
Synthetic vectors here are isolated test doubles, never used by the product, demo or evaluation."""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "ingest"))
from backend.app.services import locations, retrieval  # noqa: E402
from backend.app.services.retrieval import Filters, VectorIndex, result_state  # noqa: E402
from backend.app.services.taxonomy import NEGATIVE_FACTS, record_kind  # noqa: E402


def _ix(ids, lat, lon, kinds, vecs=None):
    ix = VectorIndex()
    n = len(ids)
    ix.vecs = np.asarray(vecs if vecs is not None else np.eye(n, 2), dtype=np.float32)
    ix.ids = ids
    ix.pos = {p: k for k, p in enumerate(ids)}
    ix.lat, ix.lon = np.array(lat, float), np.array(lon, float)
    ix.cat = np.array(["x"] * n, dtype=object)
    ix.state = np.array(["S"] * n, dtype=object)
    ix.kind = np.array(kinds, dtype=object)
    ix.id_rank = np.argsort(np.argsort(np.array(ids, dtype=object)))
    ix.loaded = True
    return ix


# ---------------- eligibility filters ----------------
def test_kind_filter_is_a_mask_only():
    ix = _ix(["a", "b", "c"], [19, 19, 19], [73, 73, 73], ["place", "activity", "destination"], [[1, 0], [1, 0], [0.5, 0.5]])
    s = ix.scores(np.array([1, 0], np.float32))
    m, _ = ix.eligible(Filters(kinds=["place", "destination"]))
    assert [ix.ids[i] for i in ix.rank(s, m, 10)] == ["a", "c"]
    m_all, _ = ix.eligible(Filters())
    assert [ix.ids[i] for i in ix.rank(s, m_all, 10)] == ["a", "b", "c"]  # same scores, nothing re-weighted


def test_bbox_filter_inclusive_and_combined():
    ix = _ix(["in", "edge", "out"], [19.0, 19.5, 25.0], [73.0, 73.5, 80.0], ["place"] * 3)
    m, _ = ix.eligible(Filters(bbox=(18.5, 72.5, 19.5, 73.5)))
    assert m.tolist() == [True, True, False]
    m, _ = ix.eligible(Filters(bbox=(18.5, 72.5, 19.5, 73.5), kinds=["activity"]))
    assert m.tolist() == [False, False, False]


def test_api_rejects_bad_bbox_kind_and_pool():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    c = TestClient(app)
    bad = [
        ("/api/search/discover", {"query": "fort", "filters": {"bbox": {"south": 20, "west": 73, "north": 19, "east": 74}}}),
        ("/api/search/discover", {"query": "fort", "filters": {"bbox": {"south": 19, "west": 73, "north": 95, "east": 74}}}),
        ("/api/search/discover", {"query": "fort", "filters": {"kinds": ["hotel"]}}),
        ("/api/search/recall", {"query": "fort", "pool_size": 75}),
        ("/api/search/discover", {"query": " "}),
        ("/api/search/discover", {"query": "x" * 5000}),
    ]
    for path, body in bad:
        r = c.post(path, json=body)
        assert r.status_code == 422, (path, body, r.status_code)


# ---------------- deterministic location detection ----------------
@pytest.fixture
def gaz(monkeypatch):
    entries = []
    for state, names in locations.STATE_NAMES.items():
        entries += [(n, {"type": "state", "name": state, "state": state, "place_id": None}) for n in names]
    entries += [("mumbai", {"type": "destination", "name": "Mumbai", "state": "Maharashtra", "place_id": "d1"}),
                ("मुंबई", {"type": "destination", "name": "Mumbai", "state": "Maharashtra", "place_id": "d1"}),
                ("pune", {"type": "destination", "name": "Pune", "state": "Maharashtra", "place_id": "d2"})]
    entries.sort(key=lambda e: -len(e[0]))
    monkeypatch.setattr(locations.GAZ, "entries", entries)


def test_detect_stated_and_attached_suffix(gaz):
    d = locations.detect("A quiet beach near Mumbai")
    assert [(x["name"], x["certainty"]) for x in d] == [("Mumbai", "stated")]
    d = locations.detect("मुंबईजवळ शांत ठिकाण सुचवा")  # Marathi postposition attached to the name
    assert d and d[0]["name"] == "Mumbai"


def test_detect_uncertain_phrases(gaz):
    assert locations.detect("शायद राजस्थान में एक किला था")[0]["certainty"] == "uncertain"
    assert locations.detect("maybe Kerala, a backwater village")[0]["certainty"] == "uncertain"
    two = locations.detect("Kerala or Goa beach")
    assert {x["name"] for x in two} == {"Kerala", "Goa"} and all(x["certainty"] == "uncertain" for x in two)


def test_detect_no_false_hits(gaz):
    assert locations.detect("We went to a fort, there was no waterfall nearby") == []
    assert locations.detect("पहाड़ पर मंदिर गया था, वहाँ बहुत सीढ़ियाँ थीं") == []  # "या" inside words is not "or"
    assert locations.detect("Punekar") == []  # no match inside a longer Latin word
    # destination inside its own state is one consistent location, not an ambiguity
    d = locations.detect("temple in Pune, Maharashtra")
    assert all(x["certainty"] == "stated" for x in d)


# ---------------- record kinds and conservative facts ----------------
def test_record_kind_rules():
    assert record_kind("Watch the Sunset", "viewpoint", "do", False) == "activity"
    assert record_kind("Sunset Point", "viewpoint", "see", False) == "place"
    assert record_kind("Picnic @ Summer Palace lawns", "palace", "do", False) == "activity"
    assert record_kind("Wankhede Stadium", "other", "do", False) == "place"
    assert record_kind("Pune", "city", "", True) == "destination"


def test_negative_facts_are_conservative():
    # a fort or palace can contain a shrine; an island, beach or hill can contain a cave
    assert "fort" not in NEGATIVE_FACTS["worship"] and "palace" not in NEGATIVE_FACTS["worship"]
    for c in ("beach", "island", "hill", "fort"):
        assert c not in NEGATIVE_FACTS["cave"]
    assert "palace" not in NEGATIVE_FACTS["fort"]


def test_query_text_never_answers_clues():
    """'no waterfall nearby' must not turn into waterfall=yes: clue answers only come from the user's buttons."""
    src = (ROOT / "backend" / "app" / "main.py").read_text()
    recall_src = src[src.index("def recall("):src.index("def refine(")]
    assert "answers" not in recall_src.split("_recall_view(sess, [],")[0]  # starts with an empty answer list
    assert "_recall_view(sess, [], " in recall_src


# ---------------- result state / calibration wording ----------------
def test_uncalibrated_and_unreliable_calibration_use_cautious_wording(monkeypatch):
    msg = "Possible candidates. We cannot reliably identify the exact place from the available evidence."
    monkeypatch.setattr(retrieval, "calibration", lambda: None)
    assert result_state(0.9)["message"] == msg
    monkeypatch.setattr(retrieval, "calibration", lambda: {"no_match_threshold": 0.5, "reliable": False})
    assert result_state(0.9)["message"] == msg and result_state(0.1)["message"] == msg
    monkeypatch.setattr(retrieval, "calibration", lambda: {"no_match_threshold": 0.5, "reliable": True})
    assert result_state(0.1)["state"] == "no_reliable_match"
    assert result_state(None)["state"] == "no_results"


# ---------------- OSM cache assembly ----------------
def test_osm_build_from_cache_validates_dedupes_and_writes_atomically(tmp_path, monkeypatch):
    import osm
    raw = tmp_path / "raw"
    (raw / "osm_overpass").mkdir(parents=True)
    proc = tmp_path / "proc"
    proc.mkdir()
    monkeypatch.setattr(osm.config, "RAW_DIR", raw)
    monkeypatch.setattr(osm, "FEATURES_PATH", proc / "osm_features.jsonl")
    monkeypatch.setattr(osm, "STATUS_PATH", proc / "status.json")
    monkeypatch.setattr(osm, "LOCK_PATH", proc / ".lock")
    pts = proc / "points.jsonl"
    pts.write_text(json.dumps({"lat": 18.95, "lon": 72.85}) + "\n" + json.dumps({"lat": 19.05, "lon": 72.85}) + "\n")
    cells = osm.cells_for_points(pts)
    b0, b1 = osm.cell_bbox(*cells[0]), osm.cell_bbox(*cells[1])
    el = {"type": "node", "id": 1, "lat": 18.96, "lon": 72.86, "tags": {"natural": "waterfall", "name": "W"}}

    def cache(name, bbox, payload):
        key = json.dumps({"d": {"data": osm.QUERY.replace("{b}", bbox)}})
        (raw / "osm_overpass" / name).write_text(json.dumps({"key": key, "payload": payload, "retrieved_at": "t"}))

    cache("a.json", b0, {"elements": [el, el]})  # duplicate element inside one response
    cache("b.json", b1, {"elements": [el], "remark": "runtime error: Query timed out"})  # partial -> invalid
    (raw / "osm_overpass" / "c.json").write_text("{not json")  # partially written file
    st = osm.build_from_cache(pts)
    feats = [json.loads(l) for l in open(proc / "osm_features.jsonl")]
    assert len(feats) == 1 and feats[0]["osm_ref"] == "node/1"
    assert st["cells_completed"] == 1 and b1 in st["cells_pending"]
    assert b1 in st["invalid_cache_entries"] and any("c.json" in k for k in st["invalid_cache_entries"])
    assert not (proc / "osm_features.tmp").exists()  # written via temp file + atomic rename


def test_osm_validate_payload():
    import osm
    assert osm.validate_payload({"elements": []}) is None
    assert osm.validate_payload({"elements": [], "remark": "runtime error: out of memory"})
    assert osm.validate_payload([]) and osm.validate_payload({"x": 1})


# ---------------- stale vectors are never served ----------------
def test_index_load_drops_stale_vectors(tmp_path, monkeypatch):
    import sqlite3
    from backend.app import config
    idx = tmp_path / "index"
    v = idx / "v1"
    v.mkdir(parents=True)
    np.save(v / "vectors.npy", np.eye(2, 4, dtype=np.float32))
    (v / "ids.json").write_text(json.dumps(["p1", "p2"]))
    (v / "manifest.json").write_text(json.dumps({"index_version": "v1", "dim": 4, "text_hashes": ["h1", "OLD"]}))
    (idx / "CURRENT").write_text("v1")
    db = tmp_path / "t.sqlite"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE places (place_id TEXT, lat REAL, lon REAL, category TEXT, state TEXT, embed_text_hash TEXT, record_kind TEXT)")
    con.executemany("INSERT INTO places VALUES (?,?,?,?,?,?,?)", [("p1", 1, 1, "c", "S", "h1", "place"), ("p2", 1, 1, "c", "S", "NEW", "place")])
    con.commit(); con.close()

    def conn():
        c = sqlite3.connect(db)
        c.row_factory = sqlite3.Row
        return c
    monkeypatch.setattr(config, "INDEX_DIR", idx)
    monkeypatch.setattr(retrieval, "CURRENT", idx / "CURRENT")
    monkeypatch.setattr(retrieval, "connect", conn)
    ix = VectorIndex()
    ix.load()
    assert ix.loaded and ix.ids == ["p1"] and ix.stale_dropped == 1


# ---------------- credential leakage ----------------
def test_no_credentials_in_repo_or_bundle():
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert ".env" not in tracked
    # a literal key/token or the competition host; reading the key from the environment is fine
    pat = re.compile(r"(api-[0-9a-f]{8}\.bharatgen|Bearer\s+[A-Za-z0-9_\-]{16,}|PARAM2_API_KEY\s*=\s*['\"]?[A-Za-z0-9_\-]{16,})")
    hits = []
    for f in tracked:
        p = ROOT / f
        if p.suffix in {".py", ".ts", ".tsx", ".md", ".json", ".sh", ".toml", ".txt", ".csv", ".jsonl", ".html", ".js", ".example", ".yml", ".yaml"} and p.exists() and p.stat().st_size < 5_000_000:
            if pat.search(p.read_text(errors="ignore")):
                hits.append(f)
    dist = ROOT / "frontend" / "dist"
    for p in dist.rglob("*.js") if dist.exists() else []:
        if pat.search(p.read_text(errors="ignore")) or "PARAM2_API" in p.read_text(errors="ignore"):
            hits.append(str(p))
    assert hits == [], hits


def test_feature_switches_block_endpoints(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app import config, main
    monkeypatch.setitem(config.FEATURES, "twin", False)
    c = TestClient(main.app)
    r = c.post("/api/search/similar", json={"place_id": "x"})
    assert r.status_code == 403 and "feature_disabled" in r.text
    assert c.post("/api/compare", params={"a": "x", "b": "y"}).status_code == 403
    assert c.get("/api/health").json()["features"]["twin"] is False


def test_unknown_api_route_is_404():
    from fastapi.testclient import TestClient
    from backend.app import main
    assert TestClient(main.app).get("/api/nonexistent").status_code == 404


from backend.app import config  # noqa: E402


def _mock_client(tmp_path, prompt_tokens, seen):
    import httpx
    from backend.app.services.param2 import Param2Client

    def handler(req):
        body = json.loads(req.content)
        seen.append(body)
        n = len(body["input"])
        return httpx.Response(200, json={"data": [{"index": i, "embedding": [1.0] + [0.0] * (config.PARAM2_EXPECTED_DIM - 1)} for i in range(n)],
                                         "usage": {"prompt_tokens": prompt_tokens}})
    c = Param2Client(base_url="http://param2.test", api_key="k", db_path=tmp_path / "t.sqlite")
    c._http = httpx.Client(transport=httpx.MockTransport(handler))
    return c


def test_adapter_sends_only_documented_fields_and_instruction(tmp_path):
    seen = []
    c = _mock_client(tmp_path, 20, seen)
    c.embed_query("lake temple", purpose="t", instruction=config.PARAM2_QUERY_INSTRUCTION)
    assert seen[-1]["instruction"] == config.PARAM2_QUERY_INSTRUCTION and set(seen[-1]) == {"model", "input", "instruction"}
    c.embed_query("lake temple", purpose="t", instruction=None)
    assert "instruction" not in seen[-1]
    import pytest
    with pytest.raises(ValueError):
        c._embed_batch(["x"], "t", temperature=0.1)


def test_long_memory_never_silently_truncated(tmp_path):
    from backend.app.services.param2 import InputTooLong
    import pytest
    v, n = _mock_client(tmp_path, 1500, []).embed_query_checked("a long memory", purpose="t")
    assert n == 1500 and v.shape[0] == config.PARAM2_EXPECTED_DIM
    with pytest.raises(InputTooLong):  # the endpoint caps usage at the limit when it truncates
        _mock_client(tmp_path, config.PARAM2_MAX_INPUT_TOKENS, []).embed_query_checked("x" * 9000, purpose="t")


def test_recall_accepts_multi_paragraph_memory_and_rejects_over_limit():
    from backend.app import main
    long_ok = ("We drove up a ghat road with many hairpin bends. " * 80).strip()  # ~4000 chars, several paragraphs
    assert len(long_ok) <= config.MAX_RECALL_CHARS
    main.RecallIn(query=long_ok)
    with __import__("pytest").raises(Exception):
        main.RecallIn(query="x" * (config.MAX_RECALL_CHARS + 1))
    with __import__("pytest").raises(Exception):
        main.QueryIn(query="x" * (config.MAX_QUERY_CHARS + 1))  # Discover keeps the short limit


def test_mumbai_boundary_scope():
    from backend.app.services.geo_boundary import available, in_mumbai
    if not available():
        import pytest
        pytest.skip("boundary file not present")
    assert in_mumbai(18.922, 72.8347)          # Gateway of India
    assert in_mumbai(18.951, 72.811)           # Girgaon Chowpatty (on the shore, within tolerance)
    assert not in_mumbai(18.9633, 72.9315)     # Elephanta: separate nearby destination, outside Greater Mumbai
    assert not in_mumbai(19.186, 72.975)       # Thane
    assert not in_mumbai(19.077, 72.998)       # Vashi, Navi Mumbai
    assert not in_mumbai(18.75, 73.40)         # Lonavala


def test_recall_session_keeps_scope_filter():
    """Regression: Recall rebuilds filters from the session; the geographical scope must survive."""
    import inspect
    from backend.app import main
    src = inspect.getsource(main)
    assert '"scope": f.scope' in src and 'scope=meta.get("scope")' in src


def test_browse_makes_no_model_call_and_is_not_ranked():
    """Start-screen browse: no Param 2 call, deterministic photo-first then A-Z order, scope respected."""
    import inspect
    from backend.app import main
    src = inspect.getsource(main.browse)
    assert "embed" not in src and "get_client" not in src
    assert "has_img" in src and 'r["name"].lower()' in src
    assert "in_mumbai" in src


def test_area_kind_is_outside_default_kinds_but_allowed():
    """Neighbourhood/suburb records are kind "area": accepted by the API, excluded by the product default kinds."""
    from backend.app.main import FilterIn
    from scripts.evaluate import PRODUCT_DEFAULT_KINDS
    assert "area" not in PRODUCT_DEFAULT_KINDS
    assert FilterIn(kinds=["area"]).kinds == ["area"]
    import inspect
    from scripts import build_places
    assert build_places.AREA_CLASSES == {"neighborhood", "suburb"}
    assert 'rkind = "area"' in inspect.getsource(build_places.main)


def test_input_check_refuses_obvious_junk_but_not_real_queries():
    from backend.app.services.input_check import check_query
    for junk in ["asdfghjkl", "aaaaaaa", "ठठठठठ", "test test test", "12345 !!!", "sdkfj lskdjf", "hhhhhh jjjjj"]:
        assert check_query(junk) is not None, junk
    for real in ["beach", "Juhu", "koi dhyan karne ki jagha", "शांत मंदिर", "கடற்கரை", "A popular beach with many food stalls.",
                 "strengths of the fort walls", "rhythm of the waves", "dhyan", "Kanheri caves"]:
        assert check_query(real) is None, real


def test_unclear_input_returns_no_results_and_makes_no_model_call(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app import main
    called = []
    monkeypatch.setattr(main, "get_client", lambda: called.append(1))
    monkeypatch.setattr(main.INDEX, "require", lambda: None)
    c = TestClient(main.app)
    r = c.post("/api/search/discover", json={"query": "asdfghjkl qwrtzp"}).json()
    assert r["state"] == "unclear_input" and r["results"] == [] and not called
    r = c.post("/api/search/recall", json={"query": "aaaaaaaa"}).json()
    assert r["state"] == "unclear_input" and r["next_questions"] == [] and not called


def test_venues_listed_under_do_are_places_but_real_activities_stay_activities():
    from backend.app.services.taxonomy import record_kind
    for name in ["Coastal Road Promenade", "Mahalaxmi Racecourse", "Regal Cinema", "Prithvi Theatre", "Priyadarshini Space Planetarium"]:
        assert record_kind(name, "activity", "do", False) == "place", name
    for name in ["Stay at a Houseboat", "Nehru Trophy Snake Boat Races", "Gilbert Trail"]:
        assert record_kind(name, "activity", "do", False) == "activity", name
    from scripts.build_places import PLACE_CLASSES
    assert {"promenade", "street", "movie theater"} <= PLACE_CLASSES and not {"festival", "airshow", "hiking trail"} & PLACE_CLASSES
