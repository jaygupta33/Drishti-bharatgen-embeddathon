"""Deterministic geospatial helpers. Straight-line (great-circle) distances only, never road distance."""
from __future__ import annotations

import math

import numpy as np

R_EARTH_M = 6371008.8


def valid_coord(lat, lon) -> bool:
    return lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180


def in_india_bbox(lat, lon) -> bool:
    # Coarse bounding box for India incl. islands; used only to catch broken coordinates.
    return valid_coord(lat, lon) and 6.0 <= lat <= 37.6 and 68.0 <= lon <= 97.5


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH_M * math.asin(math.sqrt(a))


def haversine_np(lat, lon, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
    p1, p2 = np.radians(lat), np.radians(lats)
    dp, dl = p2 - p1, np.radians(lons - lon)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R_EARTH_M * np.arcsin(np.sqrt(a))


def _project(lat0, lon0, pts):
    """Local equirectangular projection (metres) around (lat0, lon0); accurate to <1% within ~20 km."""
    k = math.cos(math.radians(lat0))
    a = np.asarray(pts, dtype=float)
    x = np.radians(a[:, 1] - lon0) * k * R_EARTH_M
    y = np.radians(a[:, 0] - lat0) * R_EARTH_M
    return x, y


def _point_in_polygon(x, y) -> bool:
    # ray casting with the query point at the origin
    inside = False
    n = len(x)
    j = n - 1
    for i in range(n):
        if (y[i] > 0) != (y[j] > 0):
            xint = x[i] + (0 - y[i]) * (x[j] - x[i]) / (y[j] - y[i])
            if xint > 0:
                inside = not inside
        j = i
    return inside


def _dist_to_polyline(x, y) -> float:
    if len(x) == 1:
        return float(math.hypot(x[0], y[0]))
    ax, ay, bx, by = x[:-1], y[:-1], x[1:], y[1:]
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = np.where(L2 > 0, np.clip(-(ax * dx + ay * dy) / np.where(L2 > 0, L2, 1), 0, 1), 0)
    px, py = ax + t * dx, ay + t * dy
    return float(np.min(np.hypot(px, py)))


def distance_to_geom_m(lat, lon, geom: dict) -> tuple[float, str]:
    """Returns (distance_m, method). Polygon interior -> 0."""
    t = geom["type"]
    if t == "point":
        la, lo = geom["coords"][0]
        return haversine_m(lat, lon, la, lo), "haversine_point"
    parts = geom["parts"] if t == "multiline" else [geom["coords"]]
    best = float("inf")
    for p in parts:
        if not p:
            continue
        x, y = _project(lat, lon, p)
        if t == "polygon" and len(p) > 3 and _point_in_polygon(x, y):
            return 0.0, "inside_polygon"
        best = min(best, _dist_to_polyline(x, y))
    return best, ("point_to_polygon_edge" if t == "polygon" else "point_to_line_local_projection")
