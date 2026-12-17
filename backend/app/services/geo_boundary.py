"""Verified region boundaries for geographical eligibility filters (ordinary geometry, no model).

Greater Mumbai = the administrative boundary of the city of Mumbai (Municipal Corporation of Greater Mumbai),
OpenStreetMap relation 7888990 (ODbL, © OpenStreetMap contributors), saved in data/processed/mumbai_boundary.geojson.
It excludes the wider Mumbai Metropolitan Region (Thane, Navi Mumbai, Mira-Bhayandar, Vasai-Virar, Elephanta, ...).

Shore tolerance: the OSM polygon follows the coastline, so beaches, sea forts and promenades recorded on the shore
(Girgaon Chowpatty 357 m, Bandra Fort 1 m, Aksa Beach 12 m outside) and Sanjay Gandhi National Park (which straddles
the boundary; its Wikidata point is 1.18 km outside) would be excluded. Points within TOLERANCE_M of the boundary are
therefore included. Checked on the data (17 Dec 2026): the nearest place of another municipality is Thane Creek at
1.47 km and Masunda Lake, Thane at 1.78 km. In addition, a point within the tolerance is NOT included if it lies inside a
neighbouring municipal corporation (Thane city OSM relation 7120000, Mira-Bhayandar 13180677, Navi Mumbai 13180880;
data/processed/mmr_neighbours.geojson), so the tolerance can only reach the sea and the national park, never a
neighbouring city.
"""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np

from .. import config

BOUNDARY_PATH = config.PROCESSED_DIR / "mumbai_boundary.geojson"
TOLERANCE_M = 1250.0
NEIGHBOURS_PATH = config.PROCESSED_DIR / "mmr_neighbours.geojson"


@lru_cache(maxsize=1)
def _neighbour_polys():
    if not NEIGHBOURS_PATH.exists():
        return []
    out = []
    for f in json.loads(NEIGHBOURS_PATH.read_text())["features"]:
        g = f["geometry"]
        for p in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
            out.append([np.array(r, dtype=float) for r in p])
    return out


@lru_cache(maxsize=1)
def _polys():
    if not BOUNDARY_PATH.exists():
        return []
    g = json.loads(BOUNDARY_PATH.read_text())["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [[np.array(r, dtype=float) for r in p] for p in polys]


def _in_ring(lat, lon, ring):
    x, y = ring[:, 0], ring[:, 1]
    xj, yj = np.roll(x, 1), np.roll(y, 1)
    lat = np.asarray(lat, float)[..., None]
    lon = np.asarray(lon, float)[..., None]
    cross = ((y > lat) != (yj > lat)) & (lon < (xj - x) * (lat - y) / (yj - y + 1e-15) + x)
    return np.count_nonzero(cross, axis=-1) % 2 == 1


def _near_boundary(lat, lon, tol_m):
    """Distance (equirectangular, metres) from each point to the nearest boundary segment <= tol_m."""
    out = np.zeros(lat.shape, dtype=bool)
    flat_lat, flat_lon, flat_out = lat.reshape(-1), lon.reshape(-1), out.reshape(-1)
    for i, (la, lo) in enumerate(zip(flat_lat, flat_lon)):
        if not (18.8 <= la <= 19.4 and 72.6 <= lo <= 73.2):
            continue
        k = np.cos(np.radians(la))
        for p in _polys():
            r = p[0]
            ax, ay = (r[:-1, 0] - lo) * 111320 * k, (r[:-1, 1] - la) * 110540
            dx, dy = (r[1:, 0] - r[:-1, 0]) * 111320 * k, (r[1:, 1] - r[:-1, 1]) * 110540
            t = np.clip(-(ax * dx + ay * dy) / (dx * dx + dy * dy + 1e-12), 0, 1)
            if np.hypot(ax + t * dx, ay + t * dy).min() <= tol_m:
                flat_out[i] = True
                break
    return out


def in_mumbai(lat, lon, tolerance_m: float = TOLERANCE_M):
    """Point(s) in Greater Mumbai: inside the boundary (holes respected) or within the shore tolerance."""
    lat_a, lon_a = np.asarray(lat, float), np.asarray(lon, float)
    out = np.zeros(lat_a.shape, dtype=bool)
    for p in _polys():
        inside = _in_ring(lat_a, lon_a, p[0])
        for hole in p[1:]:
            inside &= ~_in_ring(lat_a, lon_a, hole)
        out |= inside
    if tolerance_m and _polys():
        near = _near_boundary(lat_a, lon_a, tolerance_m) & ~out
        if near.any():
            for p in _neighbour_polys():
                inside_n = _in_ring(lat_a, lon_a, p[0])
                for hole in p[1:]:
                    inside_n &= ~_in_ring(lat_a, lon_a, hole)
                near &= ~inside_n
        out = out | near
    return bool(out) if out.shape == () else out


def available() -> bool:
    return bool(_polys())
