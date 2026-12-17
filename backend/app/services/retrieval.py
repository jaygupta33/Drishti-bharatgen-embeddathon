"""Direct retrieval: confirmed eligibility filters -> exact cosine (dot product of L2-normalised
Param 2 vectors) -> top-K with a stable place-id tie-break. There is no second ranking stage."""
from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass

import numpy as np

from .. import config
from ..db import connect
from .geography import haversine_np

CURRENT = config.INDEX_DIR / "CURRENT"


class IndexUnavailable(RuntimeError):
    pass


@dataclass
class Filters:
    origin: tuple[float, float] | None = None
    radius_km: float | None = None
    categories: list[str] | None = None
    exclude_categories: list[str] | None = None
    states: list[str] | None = None
    exclude_ids: list[str] | None = None
    kinds: list[str] | None = None  # record kinds: destination | place | activity (user-visible Kind filter)
    bbox: tuple[float, float, float, float] | None = None  # (south, west, north, east): "Search this area"
    scope: str | None = None  # "mumbai" = inside the verified Greater Mumbai boundary (geo_boundary.py); None = all
    neighbourhoods: list[str] | None = None  # Wikivoyage district pages, e.g. "Mumbai/South"


class VectorIndex:
    def __init__(self):
        self.lock = threading.Lock()
        self.version = None
        self.loaded = False
        self.error = None

    def load(self):
        with self.lock:
            try:
                if not CURRENT.exists():
                    raise IndexUnavailable("No vector index has been built yet.")
                # PATA_INDEX_VERSION pins an index version (offline evaluation of a candidate index only;
                # the server normally follows CURRENT)
                vdir = config.INDEX_DIR / (os.getenv("PATA_INDEX_VERSION") or CURRENT.read_text().strip())
                manifest = json.loads((vdir / "manifest.json").read_text())
                vecs = np.load(vdir / "vectors.npy")
                ids = json.loads((vdir / "ids.json").read_text())
                if vecs.shape != (len(ids), manifest["dim"]):
                    raise IndexUnavailable("Index vectors and ids are misaligned; refusing to serve.")
                conn = connect()
                has_dest = any(c[1] == "destination" for c in conn.execute("PRAGMA table_info(places)"))
                rows = {r["place_id"]: r for r in conn.execute(
                    "SELECT place_id, lat, lon, category, state, embed_text_hash, record_kind"
                    + (", destination" if has_dest else ", '' AS destination") + " FROM places")}
                conn.close()
                stale = [i for i, h in zip(ids, manifest["text_hashes"]) if i not in rows or rows[i]["embed_text_hash"] != h]
                stale_set = set(stale)
                keep = [k for k, i in enumerate(ids) if i not in stale_set]
                self.vecs = vecs[keep]
                self.ids = [ids[k] for k in keep]
                self.pos = {pid: k for k, pid in enumerate(self.ids)}
                self.lat = np.array([rows[i]["lat"] for i in self.ids], dtype=float)
                self.lon = np.array([rows[i]["lon"] for i in self.ids], dtype=float)
                self.cat = np.array([rows[i]["category"] for i in self.ids], dtype=object)
                self.state = np.array([rows[i]["state"] for i in self.ids], dtype=object)
                self.kind = np.array([rows[i]["record_kind"] or "place" for i in self.ids], dtype=object)
                self.dest = np.array([rows[i]["destination"] or "" for i in self.ids], dtype=object)
                from .geo_boundary import in_mumbai
                self.in_mumbai = in_mumbai(self.lat, self.lon) if len(self.ids) else np.zeros(0, bool)
                self.id_rank = np.argsort(np.argsort(np.array(self.ids, dtype=object)))
                self.manifest = manifest
                self.version = manifest["index_version"]
                self.stale_dropped = len(stale)
                self.loaded = True
                self.error = None
            except (IndexUnavailable, FileNotFoundError, KeyError, ValueError) as e:
                self.loaded = False
                self.error = str(e)

    def require(self):
        if not self.loaded:
            self.load()
        if not self.loaded:
            raise IndexUnavailable(self.error or "Index unavailable")

    def eligible(self, f: Filters) -> tuple[np.ndarray, np.ndarray | None]:
        self.require()
        mask = np.ones(len(self.ids), dtype=bool)
        dist_km = None
        if f.origin is not None:
            dist_km = haversine_np(f.origin[0], f.origin[1], self.lat, self.lon) / 1000.0
            if f.radius_km:
                mask &= dist_km <= f.radius_km
        if f.categories:
            mask &= np.isin(self.cat, f.categories)
        if f.exclude_categories:
            mask &= ~np.isin(self.cat, f.exclude_categories)
        if f.states:
            mask &= np.isin(self.state, f.states)
        if f.kinds:
            mask &= np.isin(self.kind, f.kinds)
        if f.bbox is not None:
            s_, w_, n_, e_ = f.bbox
            mask &= (self.lat >= s_) & (self.lat <= n_) & (self.lon >= w_) & (self.lon <= e_)
        if f.scope == "mumbai":
            mask &= self.in_mumbai
        if f.neighbourhoods:
            mask &= np.isin(self.dest, f.neighbourhoods)
        if f.exclude_ids:
            for pid in f.exclude_ids:
                if pid in self.pos:
                    mask[self.pos[pid]] = False
        return mask, dist_km

    def scores(self, qvec: np.ndarray) -> np.ndarray:
        self.require()
        return self.vecs @ qvec.astype(np.float32)

    def rank(self, scores: np.ndarray, mask: np.ndarray, top_k: int) -> list[int]:
        idx = np.nonzero(mask)[0]
        if len(idx) == 0:
            return []
        # primary: score desc; tie-break: place id asc (stable, deterministic)
        order = np.lexsort((self.id_rank[idx], -scores[idx]))
        return [int(i) for i in idx[order[:top_k]]]

    def vector_of(self, place_id: str) -> np.ndarray | None:
        self.require()
        k = self.pos.get(place_id)
        return None if k is None else self.vecs[k]


INDEX = VectorIndex()


def calibration() -> dict | None:
    p = config.INDEX_DIR / "calibration.json"
    return json.loads(p.read_text()) if p.exists() else None


def result_state(top_score: float | None, contradictions: int = 0) -> dict:
    """Result state from MEASURED thresholds only. Without calibration we never claim a strong match."""
    if top_score is None:
        return {"state": "no_results", "message": "No indexed place satisfies the current filters."}
    cal = calibration()
    if not cal or not cal.get("reliable", False):
        return {"state": "possible", "calibrated": False,
                "message": "Possible candidates. We cannot reliably identify the exact place from the available evidence."}
    if top_score < cal["no_match_threshold"]:
        return {"state": "no_reliable_match", "calibrated": True,
                "message": "No reliable match in the indexed coverage. The place may be outside our dataset, or more detail may help."}
    if cal.get("strong_threshold") and top_score >= cal["strong_threshold"] and contradictions == 0:
        return {"state": "strong", "calibrated": True, "message": "Strong candidate (still verify the evidence below)."}
    return {"state": "possible", "calibrated": True, "message": "Possible candidates. More clues may help."}
