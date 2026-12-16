"""Tests for deterministic components. Synthetic vectors here are isolated test doubles,
never used in the product, demo or evaluation."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.app.services import geography as g  # noqa: E402
from backend.app.services import refinement  # noqa: E402
from backend.app.services.param2 import Param2Client, Param2Unavailable  # noqa: E402
from backend.app.services.retrieval import Filters, VectorIndex  # noqa: E402
from backend.app.services.taxonomy import classify  # noqa: E402


def test_haversine_known_distance():
    # Mumbai CSMT to Pune station, ~120 km straight line
    d = g.haversine_m(18.9402, 72.8356, 18.5286, 73.8743) / 1000
    assert 115 < d < 125


def test_point_to_line_and_polygon():
    line = {"type": "line", "coords": [[18.0, 73.0], [18.0, 73.1]]}
    d, m = g.distance_to_geom_m(18.001, 73.05, line)
    assert 100 < d < 120 and "line" in m
    poly = {"type": "polygon", "coords": [[18.0, 73.0], [18.0, 73.1], [18.1, 73.1], [18.1, 73.0], [18.0, 73.0]]}
    assert g.distance_to_geom_m(18.05, 73.05, poly)[0] == 0.0
    assert g.distance_to_geom_m(18.05, 73.2, poly)[0] > 10000


def test_india_bbox():
    assert g.in_india_bbox(19.07, 72.87)
    assert not g.in_india_bbox(51.5, -0.12)
    assert not g.in_india_bbox(None, 72.0)


def test_classify_priority():
    assert classify("Elephanta Caves", ["archaeological site", "cave"], "see", False)[0] == "cave"
    assert classify("Sinhagad", ["hill fort"], "see", False) == ("fort", "wikidata_P31")
    assert classify("Sunset Point", [], "see", False) == ("viewpoint", "name_keyword")
    assert classify("Something", [], "do", False) == ("activity", "wikivoyage_listing_type")
    assert classify("Manali", [], "", True)[0] == "destination"


def test_refinement_never_removes_unknown(monkeypatch):
    attrs = {"a": {"lake": {"value": True}}, "b": {"lake": {"value": False}}, "c": {}}
    monkeypatch.setattr(refinement, "attributes_all", lambda: attrs)
    kept, removed = refinement.apply(["a", "b", "c"], [{"key": "lake", "answer": "yes", "strict": True}])
    assert kept == ["a", "c"] and removed == ["b"]
    kept, removed = refinement.apply(["a", "b", "c"], [{"key": "lake", "answer": "yes", "strict": False}])
    assert kept == ["a", "b", "c"] and removed == []
    kept, _ = refinement.apply(["a", "b", "c"], [{"key": "lake", "answer": "unknown", "strict": True}])
    assert kept == ["a", "b", "c"]
    st = refinement.clue_status("c", [{"key": "lake", "answer": "yes"}])
    assert st == {"matched": [], "contradicted": [], "unknown": ["lake"]}


def test_question_selection_deterministic(monkeypatch):
    attrs = {"a": {"worship": {"value": True}, "lake": {"value": True}},
             "b": {"worship": {"value": False}}, "c": {"worship": {"value": False}}}
    monkeypatch.setattr(refinement, "attributes_all", lambda: attrs)
    qs = refinement.next_questions(["a", "b", "c"], set())
    assert qs[0]["key"] == "worship"
    assert all(q["candidates_yes"] > 0 for q in qs)
    assert refinement.next_questions(["a", "b", "c"], set()) == qs


def _fake_index(vecs, ids, lat, lon, cat):
    ix = VectorIndex()
    ix.vecs = np.asarray(vecs, dtype=np.float32)
    ix.ids = ids
    ix.pos = {p: k for k, p in enumerate(ids)}
    ix.lat, ix.lon = np.array(lat, float), np.array(lon, float)
    ix.cat = np.array(cat, dtype=object)
    ix.state = np.array(["S"] * len(ids), dtype=object)
    ix.id_rank = np.argsort(np.argsort(np.array(ids, dtype=object)))
    ix.loaded = True
    return ix


def test_rank_filters_then_cosine_with_stable_ties():
    ix = _fake_index([[1, 0], [1, 0], [0, 1]], ["p2", "p1", "p3"], [19, 19, 28], [73, 73, 77], ["fort", "fort", "lake"])
    mask, dist = ix.eligible(Filters(origin=(19.0, 73.0), radius_km=50))
    assert mask.tolist() == [True, True, False]
    scores = ix.scores(np.array([1, 0], np.float32))
    order = [ix.ids[i] for i in ix.rank(scores, mask, 10)]
    assert order == ["p1", "p2"]  # equal scores -> id ascending
    mask, _ = ix.eligible(Filters(categories=["lake"]))
    assert [ix.ids[i] for i in ix.rank(scores, mask, 10)] == ["p3"]
    mask, _ = ix.eligible(Filters(exclude_ids=["p1"]))
    assert "p1" not in [ix.ids[i] for i in ix.rank(scores, mask, 10)]


def test_param2_unconfigured_is_honest(tmp_path):
    c = Param2Client(base_url="", api_key="", db_path=tmp_path / "t.sqlite")
    try:
        c.embed_query("hello")
        assert False, "should raise"
    except Param2Unavailable as e:
        assert "not configured" in str(e)
