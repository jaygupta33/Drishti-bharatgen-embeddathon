# Architecture

```
            OFFLINE (scripts/, resumable, cached)                                   ONLINE (backend/app, FastAPI on :8765)
Wikivoyage ─┐                                                                       Query text ── Param 2 (query) ──┐
Wikidata  ──┤ fetch → raw cache (data/raw, timestamped)                             User-confirmed filters ──────────┤
Wikipedia ──┤   → normalize → merge/dedupe (QID, name+distance)                     (state, radius from GPS/place,   │
Commons   ──┤   → OSM cell features (build-from-cache, atomic, locked)              category, Kind, map area)        ▼
OSM       ──┘   → three-state facts (category rules + OSM geometry)        eligibility mask ─ exact cosine ─ stable id tie-break
                → standardized whole-place text (no logistics, no OSM sentence)        │
                → eligibility (≥160 chars source text; rule D1)                        ├─ evidence, facts, map, photo (stored data)
                → Param 2 documents (hash cache) → data/index/v*/ + CURRENT            ├─ Recall: deterministic Yes/No/Unknown questions,
                                                                                       │   strict answers only remove verified contradictions
                                                                                       ├─ Twin: stored reference vector, no model call
                                                                                       └─ place-name detection → "Search near X?" (needs a click)
```

## Production ranking pipeline (unchanged, by design)
`user-confirmed eligibility filters → Param 2 embeddings → direct cosine similarity → stable ID tie-break`
(`backend/app/services/retrieval.py`). There is no second ranking stage: no BM25 fusion, CSLS, mean-centering, hubness
correction or weighted fusion. Every quality improvement acts on the **data**, through the text representation and
eligibility rules, or on **filters the user sees and controls**.

## Components
| Layer | Files | Notes |
|---|---|---|
| Model adapter | `backend/app/services/param2.py` | Only path to a model. Batching, retries, dimension check, call log without text |
| Index | `backend/app/services/retrieval.py` | NumPy matrix (`vectors.npy`) + `ids.json` + manifest with per-record text hashes. Records whose DB text hash differs from the manifest are **dropped at load** (stale vectors are never served). The `CURRENT` pointer is switched by atomic rename after the build validates |
| Filters | `Filters`: origin+radius (haversine), categories, states, kinds, bbox, exclude ids | Masks only, never weights |
| Recall | `main.py::_recall_view`, `services/refinement.py`, `services/sessions.py` | Pool of 200 (chosen on dev). Unknowns are never removed. Region "sure/unsure" is a view, not a hidden filter |
| Facts | `services/taxonomy.py`, `scripts/build_places.py::attributes_for` | Yes from category or OSM geometry within a distance. No only from conservative category exclusions. Missing data = unknown |
| Location detection | `services/locations.py` | The 8 state names plus place and town names and their aliases from Wikidata and OpenStreetMap in 20 Indian languages. Uncertainty words → "uncertain". Suggestion only |
| Feature switches | `config.FEATURES` | `PATA_FEATURE_TWIN`, `PATA_FEATURE_REFINEMENT`, `PATA_FEATURE_LOCATION_DETECTION` |
| Frontend | `frontend/src` (React 19 + Vite + Leaflet) | Discover / Recall / Place Twin, with a start screen of places. Full interface in English, Hindi and Marathi; core strings in 16 more languages |

## Data model (SQLite `data/pata.sqlite`)
`places` (id, name, category, state, destination, lat/lon, coord_source, wikidata_id, osm_id, coverage_tier, embed_text +hash,
record_kind, eligibility_note) · `aliases` (multilingual names) · `sources` (url, revision, license, excerpt) ·
`attributes` (key, value 1/0/NULL, method, evidence) · `landmarks` (OSM features + straight-line distance) · `images`
(Commons, license-checked) · `model_calls` · `feedback` (mode, place, verdict; anonymous) · `ablation_texts`.

## Privacy boundaries
Query text exists only in the request, the Param 2 call and process memory. It is not written to the DB or logs
(`--no-access-log`). Recall sessions keep the **vector**, not the text, for 30 minutes. GPS stays server-side for the
distance mask. Map tiles and Commons images load straight from OSM and Wikimedia servers, which can see the user's IP;
the privacy notice says so.
