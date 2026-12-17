# Pata — Describe the place. Discover where it is.

**BharatGen Embeddathon 2026 (Techfest 2026–27, IIT Bombay).** Pata helps people find public places in India by describing
what they remember or want to experience, in their own language.

> **The only AI model in Pata is BharatGen Param 2 Embedding.** Everything else is ordinary code (filters, geometry,
> cosine similarity, rules) and openly licensed data. No LLMs, translation, vision, speech or re-ranking models.
> See [`docs/model_calls.md`](docs/model_calls.md) for every call.

## What it does
| Workflow | Example | How |
|---|---|---|
| **Discover** (default) | `मुंबई के पास कोई शांत जगह जहाँ झरना हो और ट्रेकिंग भी कर सकें।` + "from Mumbai, within 150 km" | Query → Param 2 → confirmed filters (origin + straight-line radius, type, state) → direct cosine ranking |
| **Recall** | `बचपन में एक मंदिर गया था जो पहाड़ के ऊपर था और नीचे एक बड़ी झील थी। शायद राजस्थान में था।` | All indexed regions are searched by default. The remembered region is a view you can switch. Yes / No / Don't remember questions use only verified source facts. Unknowns are never removed. Undo and reset are available |
| **Place Twin** | "like Manali, within 300 km of Mumbai" | Stored Param 2 vector of the reference place → cosine over eligible places (reference excluded). No new model call |

Confirmed filters: origin (GPS or a known place) + straight-line radius, type, Kind (default: places and towns), state, and
"Search this map area". A place or state named in the text is only *suggested* ("Search near X?") and applies after a click.
Every result shows its source excerpt (with revision link and license), mapped nearby features where OSM data exists,
a three-state fact table (yes / no / unknown with method), a licensed photo or placeholder, an OSM link and a Google Maps directions link.

## Architecture
```
Wikivoyage ─┐                                      ┌─ SQLite: places, aliases, sources(+license, revision),
Wikidata  ──┼─ fetch (cached, resumable) ─ normalize ─ merge/dedupe ─ geo-enrich ─┤   attributes(3-state), landmarks, images
Wikipedia ──┤                                      └─ standardized whole-place text ─ Param 2 ─ versioned NumPy index
OSM/Commons ┘
Query ─ Param 2 (query) ─┐
Confirmed filters ───────┼─ eligibility mask ─ exact cosine top-K (stable id tie-break) ─ evidence + map + questions
```
- Backend: FastAPI + SQLite + NumPy (`backend/app`). Frontend: React + Vite + TypeScript + Leaflet (`frontend/`).
- Ingestion: `scripts/ingest/{wikidata,wikivoyage,osm,wikipedia,commons}.py`, `scripts/build_places.py`, `scripts/audit.py`, `scripts/build_index.py`.

## Run it
```bash
cp .env.example .env            # set PARAM2_API_KEY (server-side only), optionally PATA_CONTACT
uv venv .venv && uv pip install --python .venv/bin/python fastapi 'uvicorn[standard]' httpx pydantic numpy mwparserfromhell python-dotenv pytest
(cd frontend && npm install && npm run build)

scripts/run_pipeline.sh                      # fetch → normalize → merge → enrich → audit  (resumable)
.venv/bin/python scripts/build_index.py      # Param 2 document embeddings → data/index/
.venv/bin/uvicorn backend.app.main:app --port 8765 --no-access-log   # API + built frontend at http://localhost:8765 (or scripts/serve.sh)
# dev UI with hot reload: (cd frontend && npm run dev)  → http://localhost:5173 (proxies /api to :8765)
.venv/bin/python -m pytest -q backend/tests
```
Environment variables: `PARAM2_API_BASE_URL`, `PARAM2_API_KEY`, `PARAM2_MODEL_ID` (default `param2-embedding`),
`PARAM2_BATCH_SIZE` (16), `PATA_CONTACT` (sent in the User-Agent to Wikimedia/OSM, as their policies ask).
Pipeline knobs: `STATES="Maharashtra,Kerala"`, `PER_STATE=40` (default, as used), `OSM_LIMIT=<cells>`. OSM can be assembled from a partial cache: `scripts/ingest/osm.py --build-from-cache`.
Feature switches (`.env`): `PATA_FEATURE_TWIN`, `PATA_FEATURE_REFINEMENT`, `PATA_FEATURE_LOCATION_DETECTION`.

## API (local routes, not provider endpoints)
`GET /api/health` · `GET /api/coverage` · `GET /api/places?q=` (exact/prefix/substring name+alias lookup) · `GET /api/places/{id}` ·
`POST /api/search/discover` · `POST /api/search/recall` · `POST /api/search/refine` · `POST /api/search/similar` ·
`POST /api/compare` · `POST /api/feedback` · `GET /api/audit/model-calls`

## Data and licenses
Wikivoyage and Wikipedia text (CC BY-SA 4.0, linked to exact revisions), Wikidata (CC0), OpenStreetMap (ODbL, © OpenStreetMap
contributors), Wikimedia Commons photos (per-file license; only CC0/PD/CC BY/BY-SA shown). Details: [`docs/licenses.md`](docs/licenses.md).
The built database is not committed. Rebuild it with the pipeline.

## Privacy
Users must acknowledge the disclosure before their first search: *"Your description is sent to BharatGen Param 2 to create a text embedding…"*.
Query text is not logged or stored (access log off). Map tiles (OSM) and photos (Wikimedia) load from those servers, which see the user's IP. Recall sessions keep only the query vector in memory (30 min). GPS is optional, used only for
distance filtering and never sent to the model. Feedback is anonymous and never changes the index. Public places only.

## When the API is unavailable or expired
New Discover/Recall searches return an explicit "Param 2 unavailable" state. **No fallback model.** Browsing, name lookup,
filters, place details and Place Twin (stored vectors) keep working, if organizers allow us to keep the vectors.

## Current status and measured results (real runs, 16 Dec 2026, ~22:30 IST)
**Dataset** (`docs/data_sources.md`): 2,091 public places in 8 states (Maharashtra, Rajasthan, Kerala, Himachal Pradesh,
Tamil Nadu, Goa, Karnataka, Uttarakhand). **1,260 are searchable** (embedded with Param 2) and 831 are browse-only: either
under 160 chars of source text, or approximate position with no Wikidata identity (rule D1). Coordinates: 1,423 from
Wikivoyage listings, 353 from Wikidata, 315 approximate (town centre, shown with a dashed uncertainty circle). There are
6,158 non-English aliases and 757 licensed photos. OSM nearby features come from 325 of 461 map cells (31,125 features),
because the public Overpass servers were overloaded. Systematic Wikidata expansion is running.

**Param 2 usage** (`GET /api/audit/model-calls`): 340 calls, ≈552k tokens, almost all for document indexing. Query latency
median 552 ms, p95 1.7 s. See [`docs/model_calls.md`](docs/model_calls.md).

**Update, 17 Dec (Param 2 capability work, [`docs/param2_capability_evaluation.md`](docs/param2_capability_evaluation.md)):**
- Queries now use Param 2's documented retrieval instruction. The decision was fixed on dev before testing; on held-out
  queries it raised pooled Hit@5 from 0.200 to 0.433 and MRR from 0.148 to 0.276.
- The endpoint's 2048-token input limit was verified: longer input is silently truncated. Recall now accepts long,
  multi-paragraph memories (up to 5,000 chars) and refuses, rather than truncates, anything that reaches the limit.
- 2048 dimensions are kept: smaller sizes lose accuracy, and memory or speed is not a constraint at Pata's scale.
- Longer, source-backed place descriptions (about 1,024 tokens) improved a held-out pilot (MRR 0.210 to 0.335).
- **Live index since 17 Dec, 12:10 IST: `v20261217T063519Z`.** It has 2,129 searchable places (up from 1,246) and uses
  the longer descriptions. It was activated because end-to-end results improved against the previous index (both with
  the instruction):
  - Seed test: MRR 0.342 to 0.533, Hit@1 0.118 to 0.412.
  - Web set (68 answerable): coverage 0.397 to 0.559; end-to-end Hit@5 0.147 to 0.162 and Hit@20 0.191 to 0.221. 13
    queries got better and 5 got worse.
  - Regressions: web test-split MRR 0.132 to 0.119, and two Marathi Discover queries now lose to generic town records.
  - Record: `evaluation/index_decision_v20261217T063519Z.json`.

  The table below is the earlier baseline.

**Param 2 vs keyword, fuzzy and regex search.** This is the same index, queries and filters with only the scoring
changed; see [`docs/param2_capability_evaluation.md`](docs/param2_capability_evaluation.md) §10.

| Method (no other AI model) | Hit@1 | Hit@5 | Hit@10 | Hit@20 | MRR |
|---|---|---|---|---|---|
| **Param 2 Embedding (Pata)** | **0.274** | **0.484** | **0.516** | **0.581** | **0.366** |
| BM25 (standard search-engine ranking) | 0.129 | 0.210 | 0.258 | 0.290 | 0.167 |
| TF-IDF keyword matching | 0.113 | 0.210 | 0.242 | 0.274 | 0.160 |
| Fuzzy character-trigram matching | 0.048 | 0.177 | 0.226 | 0.323 | 0.103 |
| Regex name/alias matching | 0.000 | 0.000 | 0.016 | 0.032 | 0.003 |
| Random order (exact expectation) | 0.002 | 0.007 | 0.015 | 0.028 | 0.006 |

- Param 2 ranks the right place higher than BM25 in 36 of 62 queries; BM25 is higher in 7 (p = 9×10⁻⁶; held-out alone
  20 vs 6, p = 0.009).
- The gap comes from Hindi, Marathi and Tamil descriptions, where keyword search finds almost nothing (BM25 MRR
  0.01–0.07 vs Param 2 0.27–0.34).
- For English queries BM25 is slightly better (MRR 0.68 vs 0.61, n=11).

**Retrieval quality.** These are headline numbers on **held-out test splits**; dev numbers were used for decisions. Details
are in [`evaluation/README.md`](evaluation/README.md).

| Set (test split, in-corpus only) | n | Hit@1 | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|---|
| Web-sourced: paraphrased public travelogues and advice threads (Hindi/Marathi/English/Tamil), names masked | 11 | 0.273 | 0.364 | 0.455 | 0.317 |
| Seed: team-written before data was fetched | 17 | 0.059 | 0.294 | 0.412 | 0.184 |

By mode (web set, all splits, small n): Recall Hit@5 0.14 (n=14), Discover 0.33 (n=6), Twin Hit@1 0.50 (n=4). **Half of the
remembered places in the web set are not in the dataset at all**, so coverage is the main limit. The evaluation queries are
model-written paraphrases and labels are provisional. **No independent volunteer evaluation was done.** The no-match
threshold could not be calibrated, so results are always shown as "possible candidates".

**Open questions for organizers and the pre-start disclosure:** [`docs/organizer_questions.md`](docs/organizer_questions.md).
Feature switches: `PATA_FEATURE_TWIN`, `PATA_FEATURE_REFINEMENT`, `PATA_FEATURE_LOCATION_DETECTION` (set to `0` to turn off).
Status, limitations and offline behaviour: [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md),
[`docs/limitations.md`](docs/limitations.md), [`docs/offline_mode.md`](docs/offline_mode.md),
[`docs/architecture.md`](docs/architecture.md).

## Credits
Data: Wikivoyage, Wikipedia, Wikidata, OpenStreetMap and Wikimedia Commons contributors. Software: FastAPI, NumPy, mwparserfromhell,
React, Vite, Leaflet. Model: BharatGen Param 2 Embedding. AI coding assistants were used to write code; none run inside the product.
