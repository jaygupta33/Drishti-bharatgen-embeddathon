"""Route-level integration check against a FIXTURE database (run: PATA_DATA_DIR=<fixture> python ...).
The embedder is replaced by a deterministic stub INSIDE THIS TEST PROCESS ONLY. Never used by the product."""
import json
import os
import sys
from pathlib import Path

import numpy as np

assert os.getenv("PATA_DATA_DIR"), "set PATA_DATA_DIR to a fixture dir"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fastapi.testclient import TestClient  # noqa: E402

from backend.app import config  # noqa: E402
from backend.app.db import connect  # noqa: E402
from backend.app.services import param2  # noqa: E402


def stub_vec(text):
    rng = np.random.default_rng(abs(hash(text)) % (2**32))
    v = rng.standard_normal(config.PARAM2_EXPECTED_DIM).astype(np.float32)
    return v / np.linalg.norm(v)


# build a stub index for the fixture places
conn = connect()
rows = conn.execute("SELECT place_id, embed_text, embed_text_hash FROM places WHERE coverage_tier='rich' ORDER BY place_id").fetchall()
vdir = config.INDEX_DIR / "vtest"
vdir.mkdir(parents=True, exist_ok=True)
np.save(vdir / "vectors.npy", np.vstack([stub_vec(r[1]) for r in rows]))
(vdir / "ids.json").write_text(json.dumps([r[0] for r in rows]))
(vdir / "manifest.json").write_text(json.dumps({"index_version": "vtest", "dim": config.PARAM2_EXPECTED_DIM, "text_hashes": [r[2] for r in rows]}))
(config.INDEX_DIR / "CURRENT").write_text("vtest")


class Stub:
    configured = True
    model = "stub"
    last_status = {}

    def embed_query(self, text, purpose="query", instruction=None):
        return stub_vec(text)

    def embed_query_checked(self, text, purpose="query", instruction=None, limit=None):
        return stub_vec(text), len(text) // 3 + 7


param2._client = Stub()
from backend.app.main import app  # noqa: E402

c = TestClient(app)
ok = lambda r: (r.status_code == 200) or sys.exit(f"FAIL {r.request.url} {r.status_code} {r.text[:300]}")  # noqa: E731
r = c.get("/api/health"); ok(r); assert r.json()["index"]["loaded"]
r = c.get("/api/coverage"); ok(r); print("coverage", r.json()["total_places"], r.json()["tiers"])
r = c.get("/api/places", params={"q": "किल्ला"}); ok(r); print("lookup mr:", [(x["name"], x["matched_name"]) for x in r.json()["results"]])
r = c.post("/api/search/discover", json={"query": "lake fort", "filters": {"origin": {"lat": 18.5, "lon": 73.8}, "radius_km": 5}}); ok(r)
j = r.json(); print("discover", j["state"], j["eligible_count"], [(x["name"], x["distance_km"]) for x in j["results"]])
r = c.post("/api/search/discover", json={"query": "x y", "filters": {"radius_km": 5}}); assert r.status_code == 400, r.text
r = c.post("/api/search/recall", json={"query": "temple near river", "region": "Maharashtra", "region_certainty": "sure"}); ok(r)
j = r.json(); sid = j["session_id"]; print("recall view", j["view"], "remaining", j["remaining"], "q", [q["key"] for q in j["next_questions"]])
r = c.post("/api/search/refine", json={"session_id": sid, "answers": [{"key": "worship", "answer": "yes", "strict": True}]}); ok(r)
j = r.json(); print("strict worship=yes ->", j["remaining"], "removed", j["removed_by_strict_clues"], [(x["name"], x["clues"]) for x in j["results"]])
assert all("Fort" not in x["name"] for x in j["results"])
r = c.post("/api/search/refine", json={"session_id": sid, "answers": [{"key": "worship", "answer": "yes", "strict": False}]}); ok(r)
assert r.json()["removed_by_strict_clues"] == 0
r = c.post("/api/search/refine", json={"session_id": sid, "answers": []}); ok(r); assert r.json()["remaining"] == 3
r = c.post("/api/search/refine", json={"session_id": "nope", "answers": []}); assert r.status_code == 410
r = c.post("/api/search/similar", json={"place_id": "wd-Q2"}); ok(r); j = r.json()
assert all(x["place_id"] != "wd-Q2" for x in j["results"]); print("twin", [x["name"] for x in j["results"]])
r = c.get("/api/places/wd-Q2"); ok(r); d = r.json(); print("detail", d["name"], len(d["sources"]), "sources", d["attributes"][0])
r = c.post("/api/feedback", json={"mode": "recall", "place_id": "wd-Q2", "verdict": "this_is_the_place"}); ok(r)
r = c.get("/api/audit/model-calls"); ok(r)
print("ALL ROUTE CHECKS PASSED")
