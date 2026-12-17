"""Verified region boundaries for geographical eligibility filters (ordinary geometry, no model).

Greater Mumbai = the administrative boundary of the city of Mumbai (Municipal Corporation of Greater Mumbai),
OpenStreetMap relation 7888990 (ODbL, © OpenStreetMap contributors), saved in data/processed/mumbai_boundary.geojson.
It excludes the wider Mumbai Metropolitan Region (Thane, Navi Mumbai, Mira-Bhayandar, Vasai-Virar, Elephanta, ...).
"""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np

from .. import config

BOUNDARY_PATH = config.PROCESSED_DIR / "mumbai_boundary.geojson"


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


def in_mumbai(lat, lon):
    """Point(s) inside Greater Mumbai (holes respected). Accepts scalars or arrays."""
    lat_a, lon_a = np.asarray(lat, float), np.asarray(lon, float)
    out = np.zeros(lat_a.shape, dtype=bool)
    for p in _polys():
        inside = _in_ring(lat_a, lon_a, p[0])
        for hole in p[1:]:
            inside &= ~_in_ring(lat_a, lon_a, hole)
        out |= inside
    return bool(out) if out.shape == () else out


def available() -> bool:
    return bool(_polys())
