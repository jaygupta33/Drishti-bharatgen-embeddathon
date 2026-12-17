"""Normalize, deduplicate, merge, enrich and standardize place records -> data/pata.sqlite.

Stages (all deterministic, no AI):
  --points : write candidate_points.jsonl (for the OSM connector) and stop
  default  : full build into SQLite + merge log + data quality report
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "ingest"))
from backend.app import config  # noqa: E402
from backend.app.db import connect  # noqa: E402
from backend.app.services.geography import distance_to_geom_m, haversine_m, in_india_bbox  # noqa: E402
from backend.app.services.taxonomy import (CATEGORY_LABELS, DEST_CATEGORY, GEO_THRESHOLDS_M,  # noqa: E402
                                           WORSHIP, classify, NEGATIVE_FACTS, record_kind)
from common import read_jsonl, write_jsonl  # noqa: E402

P = config.PROCESSED_DIR
APPROX_MAX_KM = 15
AREA_CLASSES = {"neighborhood", "suburb"}  # Wikidata P31 labels that make a record kind "area"
# Wikidata P31 labels of physical places that Wikivoyage lists under "Do" (17 Dec, user-approved): such records are
# places (Marine Drive, Bandstand, theatres, racecourses), not activities, so the default "Places and towns" filter
# includes them. Festivals, air shows, trails and organisations keep kind "activity".
PLACE_CLASSES = {"thoroughfare", "promenade", "street", "esplanade", "performing arts center", "theatre building",
                 "movie theater", "airport", "heliport", "commercial traffic aerodrome", "film studio", "cultural center",
                 "horse racing venue", "Rathaus", "protected area", "built structure", "group of structures or buildings",
                 "human settlement"}
RICH_MIN_SOURCE_CHARS = 160  # chosen on the dev split only (2026-12-16)
EMBED_OSM_SENTENCE = False  # see decision note where embed_text is built
ELIGIBILITY_D1 = True  # see decision note where the tier is set
# Embedded-text variant (decided on DEV splits only; see evaluation/results/experiments_*):
#   B          standardized text (Wikivoyage + English Wikipedia lead), no OSM sentence
#   E_native   B + lead of the Hindi / state-language (Marathi, Tamil) Wikipedia article, original language, no translation
#   F_sections B + English Wikipedia sections that describe the place physically (fixed heading allow-list)
#   G_both     B + F's sections + E's native leads
TEXT_VARIANT = "B"
VARIANTS = ("B", "E_native", "F_sections", "G_both")
STATE_LANG = {"Maharashtra": "mr", "Tamil Nadu": "ta"}  # plus Hindi for every state
NATIVE_CAP, SECTION_CAP, SECTIONS_TOTAL = 350, 350, 700
MAX_DEST_KM = 150  # listing coordinates farther than this from their destination page are suspicious


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "").lower()
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def cap(text: str, n: int) -> str:
    text = (text or "").strip()
    if len(text) <= n:
        return text
    cut = text[:n]
    m = max(cut.rfind(". "), cut.rfind("। "))
    return (cut[:m + 1] if m > n * 0.5 else cut.rsplit(" ", 1)[0] + "…").strip()


def stable_id(*parts) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]


def load_inputs():
    listings = read_jsonl(P / "wv_listings.jsonl")
    dests = read_jsonl(P / "wv_destinations.jsonl")
    ents = {e["qid"]: e for e in read_jsonl(P / "wikidata_entities.jsonl")}
    expand = read_jsonl(P / "wikidata_expand_entities.jsonl")  # systematic Wikidata coverage expansion
    for e in expand:
        ents.setdefault(e["qid"], e)
    return listings, dests, ents, expand


def candidate_records(listings, dests, ents, log):
    recs = []
    # destination pages without a page coordinate (e.g. some Wikivoyage city districts) are left out of this check
    dest_coord = {d["title"]: (d["lat"], d["lon"]) for d in dests if d.get("lat") is not None and d.get("lon") is not None}
    stats = Counter()
    # a destination is "compact" if >=3 of its coordinated listings exist and 90% lie within 15 km of its centre
    by_page = defaultdict(list)
    for l in listings:
        if in_india_bbox(l["lat"], l["lon"]) and l["page"] in dest_coord:
            by_page[l["page"]].append(haversine_m(l["lat"], l["lon"], *dest_coord[l["page"]]))
    compact = {pg: len(ds) >= 3 and sorted(ds)[int(0.9 * (len(ds) - 1))] <= APPROX_MAX_KM * 1000 for pg, ds in by_page.items()}
    for d in dests:
        e = ents.get(d.get("qid") or "", {})
        lat, lon = d["lat"], d["lon"]
        if e.get("coord"):
            lat, lon = e["coord"]["lat"], e["coord"]["lon"]
        if not in_india_bbox(lat, lon):
            stats["dest_bad_coords"] += 1
            continue
        label = (e.get("labels") or {}).get("en")
        name = label if (label and "/" in d["title"]) else d["title"]  # district pages: "Mumbai/Elephanta" -> Wikidata label
        recs.append({"kind": "destination", "name": name, "page_title": d["title"], "qid": d.get("qid"), "lat": lat, "lon": lon,
                     "coord_source": "wikidata_P625", "state": d["state"], "destination": d["title"],
                     "page": d["title"], "listing_type": "destination", "section": "",
                     "texts": [("wikivoyage_lead", d["lead"], d["url"], d["revid"], d["retrieved_at"], "Lead"),
                               ("wikivoyage_understand", d["understand"], d["url"], d["revid"], d["retrieved_at"], "Understand")],
                     "alt": "", "image": None, "hours": "", "price": "", "address": ""})
    for l in listings:
        stats["listings_total"] += 1
        e = ents.get(l.get("wikidata") or "", {})
        lat, lon, src = l["lat"], l["lon"], "wikivoyage_listing"
        dc = dest_coord.get(l["page"])
        bad = (not in_india_bbox(lat, lon)) or (dc and haversine_m(lat, lon, *dc) > MAX_DEST_KM * 1000)
        if bad and e.get("coord") and in_india_bbox(e["coord"]["lat"], e["coord"]["lon"]):
            if lat is not None:
                log.append({"action": "coord_replaced", "name": l["name"], "page": l["page"],
                            "reason": "listing coords invalid or >150 km from destination; used Wikidata P625"})
            lat, lon, src = e["coord"]["lat"], e["coord"]["lon"], "wikidata_P625"
            bad = dc is not None and haversine_m(lat, lon, *dc) > MAX_DEST_KM * 1000
        if (lat is None or bad) and l["content"] and dc and compact.get(l["page"]):
            # Honest approximation: the listing is described on this destination's page and the page's
            # coordinated listings all lie close to the centre. Flagged; never enriched with OSM.
            lat, lon, src, bad = dc[0], dc[1], "approx_destination_centre", False
            stats["listing_placed_at_destination_centre"] += 1
        if lat is None or bad:
            stats["listing_dropped_no_valid_coords"] += 1
            continue
        recs.append({"kind": "listing", "name": l["name"], "qid": l.get("wikidata"), "lat": lat, "lon": lon,
                     "coord_source": src, "state": l["state"], "destination": l["page"], "page": l["page"],
                     "listing_type": l["type"], "section": l["section"],
                     "texts": [("wikivoyage_listing", l["content"], l["url"], l["revid"], l["retrieved_at"], l["section"])],
                     "alt": l["alt"], "image": l.get("image"), "hours": l["hours"], "price": l["price"],
                     "address": l["address"]})
    return recs, stats


EXPAND_DEST_KM = 40


def expansion_records(expand, dests, stats):
    """Places found by the systematic Wikidata expansion (wikidata_expand.py). Their descriptive text is the
    English Wikipedia introduction (attached later through the QID); coordinates are Wikidata P625."""
    out = []
    # destinations without a page coordinate are never the nearest destination (NaN distance)
    dl = np.asarray([np.nan if d["lat"] is None else d["lat"] for d in dests], dtype=float)
    dn = np.asarray([np.nan if d["lon"] is None else d["lon"] for d in dests], dtype=float)
    for e in expand:
        c = e.get("coord")
        name = (e.get("labels") or {}).get("en")
        if not c or not name or not in_india_bbox(c["lat"], c["lon"]):
            stats["expand_dropped_no_coords_or_label"] += 1
            continue
        d_km = np.hypot((dl - c["lat"]) * 111.0, (dn - c["lon"]) * 111.0 * np.cos(np.radians(c["lat"])))
        k = int(np.nanargmin(d_km)) if len(d_km) and not np.all(np.isnan(d_km)) else -1
        dest = dests[k]["title"] if k >= 0 and d_km[k] <= EXPAND_DEST_KM and dests[k]["state"] == e["expand_state"] else None
        out.append({"kind": "wikidata_place", "name": name, "qid": e["qid"], "lat": c["lat"], "lon": c["lon"],
                    "coord_source": "wikidata_P625", "state": e["expand_state"], "destination": dest or e["expand_state"],
                    "page": dest or "", "listing_type": "see", "section": "", "texts": [], "alt": "",
                    "image": None, "hours": "", "price": "", "address": ""})
        stats["expand_records"] += 1
    return out


def dedupe(recs, log):
    merged: list[dict] = []
    by_qid: dict[str, dict] = {}
    by_name: dict[str, list[dict]] = defaultdict(list)
    for r in recs:
        tgt = None
        if r["qid"] and r["qid"] in by_qid:
            tgt, why = by_qid[r["qid"]], "same Wikidata QID"
        else:
            for c in by_name[norm_name(r["name"])]:
                if haversine_m(r["lat"], r["lon"], c["lat"], c["lon"]) < 300 and (not r["qid"] or not c["qid"] or r["qid"] == c["qid"]):
                    tgt, why = c, "same normalized name within 300 m"
                    break
        if tgt is None:
            merged.append(r)
            if r["qid"]:
                by_qid[r["qid"]] = r
            by_name[norm_name(r["name"])].append(r)
            continue
        log.append({"action": "merge", "into": tgt["name"], "into_page": tgt["page"], "from": r["name"],
                    "from_page": r["page"], "reason": why})
        # destination records stay destination; keep listing texts as extra evidence
        tgt["texts"].extend(r["texts"])
        if not tgt["qid"] and r["qid"]:  # e.g. a Wikivoyage listing without a QID matched by an expansion item
            tgt["qid"] = r["qid"]
            by_qid[r["qid"]] = tgt
        tgt.setdefault("also_listed_in", []).append(r["page"])
        tgt["alt"] = tgt["alt"] or r["alt"]
        tgt["image"] = tgt["image"] or r["image"]
    return merged


def load_osm():
    feats = read_jsonl(P / "osm_features.jsonl")
    if not feats:
        return [], None, None
    lats, lons = [], []
    for f in feats:
        g = f["geom"]
        pts = g["parts"][0] if g["type"] == "multiline" else g["coords"]
        arr = np.asarray(pts, dtype=float)
        lats.append(arr[:, 0].mean()); lons.append(arr[:, 1].mean())
        # bounding radius of the geometry (to not miss long rivers whose centroid is far away)
        f["_rad"] = float(max(haversine_m(arr[:, 0].mean(), arr[:, 1].mean(), a, b) for a, b in
                              (pts[0], pts[-1], pts[len(pts) // 2]))) if len(pts) > 1 else 0.0
        if g["type"] == "multiline":
            allp = [p for part in g["parts"] for p in part]
            a2 = np.asarray(allp)
            f["_rad"] = float(np.max([haversine_m(lats[-1], lons[-1], a, b) for a, b in a2[:: max(1, len(a2) // 50)]]))
    global FEAT_RAD
    FEAT_RAD = np.asarray([f["_rad"] for f in feats])
    return feats, np.asarray(lats), np.asarray(lons)


FEAT_RAD = None
ALIAS_TYPES = ("place_of_worship", "attraction", "museum", "monument", "fort", "viewpoint", "waterfall", "lake",
               "beach", "park", "protected_area", "cave", "peak")


def enrich(r, feats, flats, flons):
    """Nearest named mapped features per type within thresholds. Returns landmarks + geo evidence."""
    if not feats:
        return [], {}, {}
    dlat = np.abs(flats - r["lat"]) * 111_000
    dlon = np.abs(flons - r["lon"]) * 111_000 * np.cos(np.radians(r["lat"]))
    approx = np.hypot(dlat, dlon)
    best: dict[str, tuple] = {}
    alias_hits = []
    near = approx - FEAT_RAD < 3500
    for i in np.nonzero(near)[0]:
        f = feats[i]
        thr = GEO_THRESHOLDS_M.get(f["type"])
        if thr is None and not (approx[i] - FEAT_RAD[i] < 400 or (r["qid"] and f["tags"].get("wikidata") == r["qid"])):
            continue  # untyped-threshold features only matter for alias matching very close by
        d, method = distance_to_geom_m(r["lat"], r["lon"], f["geom"])
        # alias matching: same QID tag, or same normalized name very close by
        own = {norm_name(r["name"])} | {norm_name(a) for a in r.get("self_names", ())}
        same_name = d < 200 and any(norm_name(v) in own for v in f["names"].values() if v)
        if (r["qid"] and f["tags"].get("wikidata") == r["qid"]) or same_name:
            alias_hits.append(f)
            continue  # this OSM feature IS the place; never list a place as its own nearby landmark
        if thr is None or d > thr:
            continue
        if f["type"] not in best or d < best[f["type"]][0]:
            best[f["type"]] = (d, method, f)
    landmarks = [{"feature_type": t, "name": f["names"].get("name"), "osm_ref": f["osm_ref"],
                  "distance_m": round(d), "method": m} for t, (d, m, f) in best.items()]
    landmarks.sort(key=lambda x: x["distance_m"])
    return landmarks, best, alias_hits


SURROUND_LABEL = {"coastline": "the sea coast", "beach": "beach", "bay": "bay", "lake": "lake", "water": "water body",
                  "river": "river", "waterfall": "waterfall", "peak": "hill or peak", "cliff": "cliff",
                  "forest": "forest", "protected_area": "protected nature area", "cave": "cave", "fort": "fort or palace",
                  "viewpoint": "viewpoint", "park": "park or garden"}
_TYPE_WORDS = {"lake", "tank", "talav", "talao", "sagar", "river", "nadi", "falls", "fall", "waterfall", "dhabdhaba",
               "peak", "hill", "point", "fort", "killa", "qila", "gad", "garh", "durg", "palace", "mahal", "beach",
               "cave", "caves", "forest", "park", "garden", "viewpoint", "sanctuary", "reserve", "national", "bay"}


def surroundings_sentence(landmarks) -> str:
    """Short factual sentence from OSM geometry (straight-line distances). Only feature types that describe
    the landscape or a landmark; no stations, generic attractions or worship sites."""
    parts = []
    for lm in landmarks:
        label = SURROUND_LABEL.get(lm["feature_type"])
        if not label:
            continue
        d = lm["distance_m"]
        dist = "inside it" if d == 0 else (f"{d} m" if d < 1000 else f"{d / 1000:.1f} km")
        if lm["feature_type"] == "coastline":
            parts.append("on the sea coast" if d == 0 else f"{label} {dist}")
        elif lm["name"]:
            named_type = bool(set(re.findall(r"[a-z]+", lm["name"].lower())) & _TYPE_WORDS)
            parts.append(f"{lm['name']}{'' if named_type else ' (' + label + ')'} {dist}")
        else:
            parts.append(f"a {label} {dist}")
    if not parts:
        return ""
    return "Nearby on the map: " + "; ".join(parts[:5]) + "."


_LOGISTICS = re.compile(
    r"(₹|\bRs\.?\s?\d|\bINR\b|\b\d{1,2}(:\d\d)?\s?(AM|PM|am|pm)\b|\bopen(s|ing)?\s+(daily|from|\d|on|everyday)|"
    r"\btimings?\b|\bentry fee\b|\btickets?\s+(cost|are|is|price)|\bphone\b|\+91|https?://|www\.)")


def clean_for_embedding(text: str) -> str:
    """Drop sentences that are only logistics (prices, hours, phone, URLs). The full text stays in the
    evidence shown to users; this only affects what is embedded. Deterministic."""
    sents = re.split(r"(?<=[.!?])\s+", text or "")
    kept = [x for x in sents if not _LOGISTICS.search(x)]
    out = " ".join(kept).strip()
    return out if len(out) >= 40 else (text or "")  # never empty a record by cleaning


def attributes_for(r, category, cat_method, best, elevation):
    A = {}

    def setv(k, v, method, ev):
        A[k] = {"value": v, "method": method, "evidence": ev}

    determined = cat_method in ("wikidata_P31", "name_keyword")
    # category questions: Yes from the record's own category; No ONLY where taxonomy.NEGATIVE_FACTS says the
    # category makes the feature implausible (categories are not mutually exclusive: cave temples, shrines in forts)
    for key, cats in (("worship", WORSHIP), ("fort", {"fort", "palace"}), ("museum", {"museum"}), ("cave", {"cave"})):
        if category in cats:
            setv(key, 1, cat_method, {"category": category})
        elif determined and category in NEGATIVE_FACTS.get(key, ()):
            setv(key, 0, cat_method + "_category_excludes", {"category": category})

    # geography questions: Yes with evidence, otherwise Unknown (sparse OSM is not evidence of absence)
    def geo_yes(key, types, cats=()):
        if category in cats:
            setv(key, 1, cat_method, {"category": category})
            return
        hits = [(best[t][0], t, best[t][2]) for t in types if t in best]
        if hits:
            d, t, f = min(hits, key=lambda x: x[0])
            setv(key, 1, f"osm_{t}_within_{GEO_THRESHOLDS_M[t]}m",
                 {"osm_ref": f["osm_ref"], "name": f["names"].get("name"), "distance_m": round(d)})
    geo_yes("lake", ["lake"], ("lake", "dam"))
    geo_yes("river", ["river"], ("river",))
    geo_yes("waterfall", ["waterfall"], ("waterfall",))
    geo_yes("sea", ["beach", "coastline", "bay"], ("beach",))
    geo_yes("forest", ["forest", "protected_area"], ("wildlife",))
    geo_yes("hills", ["peak", "cliff"], ("peak",))
    if "hills" not in A and elevation is not None:
        if elevation >= 900:
            setv("hills", 1, "wikidata_P2044_elevation>=900m", {"elevation_m": elevation})
    return A


def main(points_only=False):
    log: list[dict] = []
    listings, dests, ents, expand = load_inputs()
    class_labels = json.loads((P / "wikidata_class_labels.json").read_text()) if (P / "wikidata_class_labels.json").exists() else {}
    recs, stats = candidate_records(listings, dests, ents, log)
    recs += expansion_records(expand, dests, stats)
    recs = dedupe(recs, log)
    if points_only:
        write_jsonl(P / "candidate_points.jsonl", [{"lat": r["lat"], "lon": r["lon"]} for r in recs])
        print(f"{len(recs)} candidate points written; {dict(stats)}")
        return
    intros = {w["title"]: w for w in read_jsonl(P / "wikipedia_intros.jsonl")}
    native = defaultdict(dict)
    for w in read_jsonl(P / "wikipedia_native_intros.jsonl"):
        native[w["qid"]][w["lang"]] = w
    wsections = {w["title"]: w for w in read_jsonl(P / "wikipedia_sections.jsonl")}
    images = {i["file"].replace("_", " "): i for i in read_jsonl(P / "commons_images.jsonl")}
    feats, flats, flons = load_osm()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    conn = connect()
    conn.execute("CREATE TABLE IF NOT EXISTS ablation_texts (place_id TEXT, variant TEXT, text TEXT, PRIMARY KEY(place_id, variant))")
    for t in ("places", "aliases", "sources", "attributes", "landmarks", "images", "ablation_texts"):
        conn.execute(f"DELETE FROM {t}")
    tiers = Counter()
    seen_ids = set()
    for r in recs:
        e = ents.get(r["qid"] or "", {})
        pid = f"wd-{r['qid']}" if r["qid"] and e else f"wv-{stable_id(r['page'], r['name'])}"
        if pid in seen_ids:
            pid = f"wv-{stable_id(r['page'], r['name'], str(r['lat']))}"
        seen_ids.add(pid)
        p31 = [class_labels.get(c, "") for c in e.get("p31", [])]
        category, cat_method = classify(r["name"], p31, r["listing_type"], r["kind"] == "destination")
        approx = r["coord_source"].startswith("approx")
        r["self_names"] = list(e.get("labels", {}).values()) + [a for al in e.get("aliases", {}).values() for a in al] + \
            [a.strip() for a in re.split(r"[;,/]| or ", r["alt"] or "") if a.strip()]
        landmarks, best, alias_hits = ([], {}, []) if approx else enrich(r, feats, flats, flons)

        # ---- sources & text ----
        src_rows, used_texts = [], []
        for k, (kind, text, url, rev, ts, section) in enumerate(r["texts"]):
            if not text:
                continue
            sid = f"{pid}:{kind}:{k}"
            src_rows.append((sid, pid, kind, url, r["page"], section, "CC BY-SA 4.0",
                             "Wikivoyage contributors", str(rev), ts, cap(text, 1200)))
            used_texts.append((kind, text))
        wp = intros.get(e.get("enwiki") or "")
        if wp:
            src_rows.append((f"{pid}:wikipedia", pid, "wikipedia_intro", wp["url"], wp["resolved_title"], "Introduction",
                             "CC BY-SA 4.0", "Wikipedia contributors", str(wp["revid"]), wp["retrieved_at"],
                             cap(wp["extract"], 1200)))
        if e:
            src_rows.append((f"{pid}:wikidata", pid, "wikidata", f"https://www.wikidata.org/wiki/{r['qid']}", r["qid"],
                             "", "CC0 1.0", "Wikidata contributors", "", e["retrieved_at"],
                             "instance of: " + ", ".join(x for x in p31 if x)))
        if landmarks:
            src_rows.append((f"{pid}:osm", pid, "openstreetmap", "https://www.openstreetmap.org/copyright",
                             "OpenStreetMap features", "", "ODbL 1.0", "© OpenStreetMap contributors", "",
                             now, surroundings_sentence(landmarks)))

        # ---- standardized whole-place text (fixed order, per-field caps) ----
        cat_label = CATEGORY_LABELS.get(category, category)
        where = r["state"] if r["kind"] == "destination" or r["destination"] == r["state"] else f"{r['destination']}, {r['state']}"
        head = f"{r['name']}. {cat_label.capitalize()} in {where}, India."
        body = []
        if r["kind"] == "destination":
            lead = next((t for k, t in used_texts if k == "wikivoyage_lead"), "")
            und = next((t for k, t in used_texts if k == "wikivoyage_understand"), "")
            body += [cap(clean_for_embedding(lead), 600), cap(clean_for_embedding(und), 500)]
            extra = [t for k, t in used_texts if k == "wikivoyage_listing"]
            if extra:
                body.append(cap(clean_for_embedding(extra[0]), 300))
        else:
            lst = [clean_for_embedding(t) for k, t in used_texts if k == "wikivoyage_listing"]
            body += [cap(lst[0], 600)] if lst else []
            body += [cap(t, 200) for t in lst[1:2]]
        if wp:
            body.append(cap(wp["extract"], 450 if len(" ".join(body)) > 200 else 700))
        elev = e.get("elevation_m")
        if elev is not None and elev >= 300:
            body.append(f"Elevation about {int(round(elev, -1))} m.")
        body_no_osm = [b for b in body if b]
        # ---- extra source text (variants E/F/G); provenance always recorded ----
        nat_txt, sec_txt = [], []
        if r["qid"] and e:
            for lang in dict.fromkeys([STATE_LANG.get(r["state"]), "hi"]):
                nr = native.get(r["qid"], {}).get(lang) if lang else None
                if nr:
                    nat_txt.append(cap(nr["extract"], NATIVE_CAP))
                    src_rows.append((f"{pid}:wikipedia_{lang}", pid, "wikipedia_native_intro", nr["url"], nr["title"],
                                     f"Introduction ({lang})", "CC BY-SA 4.0", "Wikipedia contributors", str(nr["revid"]),
                                     nr["retrieved_at"], cap(nr["extract"], 1200)))
            ws = wsections.get(e.get("enwiki") or "")
            if ws:
                tot = 0
                for sec in ws["sections"]:
                    t = cap(clean_for_embedding(sec["text"]), SECTION_CAP)
                    if not t or tot + len(t) > SECTIONS_TOTAL:
                        break
                    sec_txt.append(t)
                    tot += len(t)
                if sec_txt:
                    src_rows.append((f"{pid}:wikipedia_sections", pid, "wikipedia_sections", ws["url"], ws["resolved_title"],
                                     "; ".join(x["heading"] for x in ws["sections"][:len(sec_txt)]), "CC BY-SA 4.0",
                                     "Wikipedia contributors", str(ws["revid"]), ws["retrieved_at"], " ".join(sec_txt)))
        variant_bodies = {"B": body_no_osm, "E_native": body_no_osm + nat_txt, "F_sections": body_no_osm + sec_txt,
                          "G_both": body_no_osm + sec_txt + nat_txt}
        sur = surroundings_sentence(landmarks)
        if sur:
            body.append(sur)
        body = [b for b in body if b]
        # ablation variant: same head + Wikivoyage text only (no Wikipedia intro, no OSM surroundings)
        orig_body = [b for b in body if b and b != sur and not b.startswith("Elevation about") and not (wp and b.startswith(wp["extract"][:40]))]
        orig_text = (head + " " + " ".join(orig_body)).strip()
        rich_chars = sum(len(t) for k, t in used_texts) + (len(wp["extract"]) if wp else 0)
        # Thin records (<160 chars of source text) crowded out real matches on the DEV split (hubness of short
        # generic texts; see docs/limitations.md). They stay as browse/lookup-only "basic" records.
        tier = "rich" if rich_chars >= RICH_MIN_SOURCE_CHARS else "basic"
        # Eligibility rule D1 (chosen on the seed DEV and web-sourced DEV splits only; see evaluation/README.md "Experiments"):
        # records whose position is only the town centre AND that have no Wikidata identity were frequent "hubs"
        # (generic short listings filling many top-10 lists). They stay browsable but are not semantically indexed.
        d1_excluded = ELIGIBILITY_D1 and tier == "rich" and r["coord_source"].startswith("approx") and not (r["qid"] and e)
        if d1_excluded:
            tier = "basic"
        rkind = record_kind(r["name"], category, r["listing_type"], r["kind"] == "destination")
        # Area rule (17 Dec, user-approved): Wikidata "neighborhood"/"suburb" records describe a whole district and were
        # top-10 "hubs" for about half of all test queries in Mumbai scope. They become kind "area": still searchable,
        # but outside the default "Places and towns" filter. Measured: Mumbai and nationwide metrics unchanged.
        if rkind == "place" and e and any(class_labels.get(c, "") in AREA_CLASSES for c in e.get("p31", [])):
            rkind = "area"
        if rkind == "activity" and e and any(class_labels.get(c, "") in PLACE_CLASSES for c in e.get("p31", [])):
            rkind = "place"
        elig_note = (None if tier == "rich" else
                     "approximate location without Wikidata identity (eligibility rule D1)" if d1_excluded else
                     f"under {RICH_MIN_SOURCE_CHARS} chars of source text")
        # Decision (web-sourced + seed DEV splits, evaluation/README.md "Experiments"; raw files in git history): the OSM "Nearby on the map"
        # sentence did not improve retrieval (B >= C on both dev sets) and would force re-embedding on every OSM update.
        # OSM evidence still drives clue facts, landmarks and display; it is not part of the embedded text.
        text_body = body if EMBED_OSM_SENTENCE else variant_bodies[TEXT_VARIANT]
        embed_text = (head + " " + " ".join(text_body)).strip() if tier == "rich" else None
        tiers[tier] += 1

        # ---- aliases (multilingual names) ----
        alias_rows = set()
        for lang, lab in e.get("labels", {}).items():
            alias_rows.add((pid, lab, lang, "wikidata_label", f"{pid}:wikidata"))
        for lang, al in e.get("aliases", {}).items():
            for a in al:
                alias_rows.add((pid, a, lang, "wikidata_alias", f"{pid}:wikidata"))
        if r["alt"]:
            for a in re.split(r"[;,/]| or ", r["alt"]):
                if a.strip():
                    alias_rows.add((pid, a.strip(), "und", "wikivoyage_alt", f"{pid}:wikivoyage_listing:0"))
        osm_id = None
        for f in alias_hits:
            osm_id = osm_id or f["osm_ref"]
            for k2, v in f["names"].items():
                lang = k2.split(":", 1)[1] if ":" in k2 else "und"
                kind = "osm_" + (k2 if ":" not in k2 else "name")
                alias_rows.add((pid, v, lang, kind, f"osm:{f['osm_ref']}"))
        alias_rows.add((pid, r["name"], "en", "primary", ""))
        if r.get("page_title") and r["page_title"] != r["name"]:
            alias_rows.add((pid, r["page_title"], "en", "wikivoyage_page_title", ""))

        # ---- images (license-checked Commons only) ----
        img = None
        for cand in (e.get("image"), r["image"]):
            if cand and cand.removeprefix("File:").replace("_", " ") in images:
                img = images[cand.removeprefix("File:").replace("_", " ")]
                break

        attrs = attributes_for(r, category, cat_method, best, e.get("elevation_m"))
        completeness = round(np.mean([bool(embed_text), bool(img), cat_method != "wikivoyage_listing_type",
                                      bool(landmarks), len(alias_rows) > 1, bool(wp)]), 2)
        conn.execute("""INSERT INTO places VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
            pid, r["name"], category, cat_method, r["listing_type"], r["state"], r["destination"],
            r["lat"], r["lon"], r["coord_source"], r["qid"] if e else None, osm_id, r["page"],
            e.get("enwiki"), e.get("elevation_m"), tier, embed_text,
            hashlib.sha256(embed_text.encode()).hexdigest() if embed_text else None, completeness, now, rkind, elig_note))
        conn.executemany("INSERT OR REPLACE INTO sources VALUES (?,?,?,?,?,?,?,?,?,?,?)", src_rows)
        conn.executemany("INSERT OR IGNORE INTO aliases VALUES (?,?,?,?,?)", sorted(alias_rows))
        conn.executemany("INSERT INTO landmarks VALUES (?,?,?,?,?,?)",
                         [(pid, lm["feature_type"], lm["name"], lm["osm_ref"], lm["distance_m"], lm["method"]) for lm in landmarks])
        conn.executemany("INSERT OR REPLACE INTO attributes VALUES (?,?,?,?,?)",
                         [(pid, k, v["value"], v["method"], json.dumps(v["evidence"], ensure_ascii=False)) for k, v in attrs.items()])
        if embed_text:
            conn.execute("INSERT OR REPLACE INTO ablation_texts VALUES (?,?,?)", (pid, "original_sources_only", orig_text))
            for vn, vb in variant_bodies.items():  # text-variant experiments (only rows that differ from B)
                if vn != "B" and vb != body_no_osm:
                    conn.execute("INSERT OR REPLACE INTO ablation_texts VALUES (?,?,?)", (pid, vn, (head + " " + " ".join(vb)).strip()))
            if sur:  # B vs C ablation texts; they only differ when an OSM sentence exists
                conn.execute("INSERT OR REPLACE INTO ablation_texts VALUES (?,?,?)",
                             (pid, "improved_no_osm", (head + " " + " ".join(body_no_osm)).strip()))
                conn.execute("INSERT OR REPLACE INTO ablation_texts VALUES (?,?,?)",
                             (pid, "improved_with_osm", (head + " " + " ".join(body)).strip()))
        if img:
            conn.execute("INSERT INTO images VALUES (?,?,?,?,?,?,?)",
                         (pid, img["file_page"], img["thumb_url"], img["author"], img["license"], img["license_url"], "Wikimedia Commons"))
    conn.execute("INSERT OR REPLACE INTO meta VALUES ('built_at', ?)", (now,))
    conn.commit()
    write_jsonl(P / "merge_log.jsonl", log)
    print(f"stats: {dict(stats)}")
    print(f"places: {len(recs)}  tiers: {dict(tiers)}  merges/coord fixes logged: {len(log)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--points", action="store_true")
    main(ap.parse_args().points)
