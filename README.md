# Drishti (दृष्टि) — Describe the place. Discover where it is.

*Renamed from **Pata** on 17 Dec 2026. Git history, the repository folder and internal names (`PATA_*` environment
variables, `scripts/`, the data-fetch User-Agent) keep the old name.*

**BharatGen Embeddathon 2026 (Techfest 2026–27, IIT Bombay).** Pata is a multilingual geographical discovery platform with a
focused Mumbai pilot and existing coverage across eight Indian states. "Drishti" means *vision* or *sight*. People find public places by describing what they
remember or want to experience, in English, Hindi, Marathi, Tamil or Hinglish.

> **The only AI model in Drishti is BharatGen Param 2 Embedding.** Everything else is ordinary code (filters, geometry,
> cosine similarity, rules) and openly licensed data. No LLMs, translation, vision, speech or re-ranking models.
> See [`docs/model_calls.md`](docs/model_calls.md) for every call, and [`docs/DRISHTI_COMPLETE_GUIDE.md`](docs/DRISHTI_COMPLETE_GUIDE.md) for the full guide.

**Interface:** a flat "paper" style, following a redesign shared by the team:
- **Look:** Nunito font (bundled, no Google Fonts request), a light grey desk with white paper cards, yellow primary
  buttons and a white header whose tabs are underlined.
- **Search box:** an index card with a red rule and ruled lines.
- **Theme:** a light/dark toggle that follows the system setting until you choose. Map tiles are darkened in dark mode;
  index cards stay paper-white.
- **Motion:** turned off when the system asks for reduced motion.
- **Start screen:** before any search, Discover shows the places in the current scope as photo cards and map markers,
  with category chips (`GET /api/browse`).
  - The list makes no model call and is **not ranked by AI**: photos first, then A to Z. The screen says so.
  - Clicking a card or marker opens the place details. A search replaces this view.

**Ranking pipeline (unchanged):** user-confirmed eligibility filters → Param 2 embeddings → direct cosine similarity →
stable ID tie-break. Results are always shown as *possible candidates*.

## Mumbai pilot
The interface opens on **Mumbai pilot** scope, with a visible switch to **All covered regions**.
- **Scope rule.** "Mumbai" is an explicit geographical eligibility filter applied *before* cosine ranking. Nothing is
  added to the query text.
- **Boundary.** The filter uses the Greater Mumbai municipal boundary (OpenStreetMap relation 7888990, ODbL), which covers
  the island city and suburbs.
  - It excludes the wider Mumbai Metropolitan Region: Thane, Navi Mumbai and Mira-Bhayandar. It also excludes Lonavala,
    Pune and Alibaug.
  - Elephanta is treated as a separate nearby destination and is outside the scope.
  - Shore points (beaches, sea forts, promenades) within 1.25 km of the coastline boundary are included, unless they fall
    inside a neighbouring municipal corporation (`backend/app/services/geo_boundary.py`, tested).
- **Coverage (live index `v20261217T080943Z`):**
  - 220 public places in Greater Mumbai: **185 searchable** and 35 browse-only (too little source text).
  - Coordinates: 3 approximate, shown with an uncertainty circle and no directions link.
  - Neighbourhood filter by Wikivoyage district: South, Fort, South Central, Western Suburbs, North Central, North and
    Eastern Suburbs. A category filter and Search This Map Area are also available.
  - **This is not full coverage of Mumbai.** Places with no open, licensed source are missing.
- **Data audit:** [`evaluation/mumbai/audit_live.json`](evaluation/mumbai/audit_live.json) counts photos, sources,
  coordinates and description lengths.
- **Showcase:** [`docs/demo_examples_mumbai.md`](docs/demo_examples_mumbai.md) has real API outputs, not pinned and not
  an evaluation.
  - A seaside evening walk returns Bandstand, Carter Road and the Coastal Road promenades.
  - The Haji Ali causeway memory (English and Marathi) returns Haji Ali Dargah at rank 1.
  - A multi-paragraph memory of forest caves returns Kanheri Caves at rank 1.
  - A Marathi query for Gothic heritage buildings returns the Victorian Gothic and Art Deco Ensembles at rank 1.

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
contributors; includes the Greater Mumbai and neighbouring municipal boundaries), Wikimedia Commons photos (per-file license; only CC0/PD/CC BY/BY-SA shown). Details: [`docs/licenses.md`](docs/licenses.md).
The built database is not committed. Rebuild it with the pipeline.

## Privacy
Users must acknowledge the disclosure before their first search: *"Your description is sent to BharatGen Param 2 to create a text embedding…"*.
Query text is not logged or stored (access log off). Map tiles (OSM) and photos (Wikimedia) load from those servers, which see the user's IP. Recall sessions keep only the query vector in memory (30 min). GPS is optional, used only for
distance filtering and never sent to the model. Feedback is anonymous and never changes the index. Public places only.

## When the API is unavailable or expired
New Discover/Recall searches return an explicit "Param 2 unavailable" state. **No fallback model.** Browsing, name lookup,
filters, place details and Place Twin (stored vectors) keep working, if organizers allow us to keep the vectors.

## Coverage, evaluation and model use (17 Dec 2026, live index `v20261217T063519Z` → `v20261217T080943Z` at 13:42 IST)

**Dataset.** 3,076 public places in 8 states: Maharashtra 567, Kerala 535, Karnataka 481, Tamil Nadu 441, Rajasthan
380, Uttarakhand 343, Himachal Pradesh 228 and Goa 101.
- **2,179 are searchable** (embedded with Param 2). 897 are browse-only because they have too little source text or an
  approximate position with no Wikidata identity.
- 1,482 places have a licensed photo.
- Sources: Wikivoyage, Wikipedia, Wikidata, OpenStreetMap and Wikimedia Commons. Licences: [`docs/licenses.md`](docs/licenses.md).
- No Google Maps or review-site data.

**Param 2 capability work** ([`docs/param2_capability_evaluation.md`](docs/param2_capability_evaluation.md); every number
comes from real requests):
- **Instruction.** Queries use the documented instruction "Retrieve text based on user query." This was decided on dev
  queries. On held-out queries it raised Hit@5 from 0.200 to 0.433 and MRR from 0.148 to 0.276.
- **Long context.** The endpoint accepts at most 2,048 tokens and silently truncates longer input.
  - Recall accepts multi-paragraph memories up to 5,000 characters and shows a token meter.
  - It refuses rather than truncates input that reaches the limit.
  - A needle-in-haystack test shows a specific detail dilutes as text grows.
  - In a synthetic test, rambling narratives lowered MRR from 0.36 to 0.04–0.12, so the UI advises distinctive details.
- **Description length.** Source-ordered place descriptions of about 1,024 tokens beat short ones on a held-out pilot
  (MRR 0.210 → 0.335).
- **Dimensions.** All 2,048 are kept; smaller sizes lost accuracy.

**Param 2 vs keyword, fuzzy and regex search** (same index, queries and filters; only scoring changes;
§10 of the capability document):

| Method (no other AI model) | Hit@1 | Hit@5 | Hit@10 | Hit@20 | MRR |
|---|---|---|---|---|---|
| **Param 2 Embedding (Pata)** | **0.274** | **0.484** | **0.516** | **0.581** | **0.366** |
| BM25 (standard search-engine ranking) | 0.129 | 0.210 | 0.258 | 0.290 | 0.167 |
| TF-IDF keyword matching | 0.113 | 0.210 | 0.242 | 0.274 | 0.160 |
| Fuzzy character-trigram matching | 0.048 | 0.177 | 0.226 | 0.323 | 0.103 |
| Regex name/alias matching | 0.000 | 0.000 | 0.016 | 0.032 | 0.003 |
| Random order (exact expectation) | 0.002 | 0.007 | 0.015 | 0.028 | 0.006 |

- **Overall.** Param 2 ranks the right place higher than BM25 in 36 of 62 queries; BM25 is higher in 7 (p = 9×10⁻⁶).
- **Where the gap comes from.** Hindi, Marathi and Tamil descriptions, where keyword search finds almost nothing.
- **English.** BM25 is slightly better (MRR 0.68 vs 0.61, n=11).

**Mumbai pilot evaluation** ([`evaluation/mumbai/`](evaluation/mumbai/)).
- **Query set.**
  - 32 queries: en 14, hi 8, mr 6 and Hinglish 4; Recall 20 and Discover 12.
  - They were **constructed by the team with AI assistance**, are diagnostic only and are **not an independent
    evaluation**.
  - The set was frozen before the enriched candidate was evaluated. Caveat: its writer knew the list of candidate
    places, and 3 queries target places that the enrichment added.
- **Results** (end-to-end, n=32):

| Index · scope | Hit@1 | Hit@5 | Hit@10 | MRR | Places eligible |
|---|---|---|---|---|---|
| Previous index · all regions | 0.219 | 0.531 | 0.656 | 0.354 | 2,078 |
| Previous index · **Mumbai scope** | 0.594 | 0.844 | 0.875 | 0.701 | 123 |
| Mumbai-enriched index · all regions | 0.344 | 0.656 | 0.812 | 0.486 | 2,126 |
| **Mumbai-enriched index · Mumbai scope (live)** | **0.625** | **0.875** | **0.938** | **0.748** | 170 |

- **Geo-filter benefit** (same index): MRR 0.354 → 0.701.
- **Dataset expansion benefit** (same scope): MRR 0.701 → 0.748. This comes from coverage: 29 → 31 targets are
  searchable. Rank changes among targets present in both indexes net to zero; 2 queries improved and 4 worsened, including
  a Hinglish query that fell from rank 4 to 9.
- **Pool and speed.** The Recall pool (top 200) contains the target for 94% of queries. Ranking takes about 1 ms; a
  Param 2 query embedding takes a median 70 ms.

**Nationwide evaluation and regressions** (same procedure; decision record
[`evaluation/index_decision_v20261217T080943Z.json`](evaluation/index_decision_v20261217T080943Z.json)):
- **Web-sourced set** (paraphrased public travelogues and threads; 68 answerable):
  - Coverage 0.559; end-to-end Hit@5 0.162 and MRR 0.108.
  - The Mumbai activation left these unchanged at every cutoff.
  - The earlier long-description activation had raised coverage from 0.397 to 0.559 and Hit@20 from 0.191 to 0.221.
- **Seed set** (team-written before data was fetched; 30 in corpus):
  - Hit@5 stayed at 0.733.
  - **Regression: Hit@1 0.500 → 0.433 and MRR 0.595 → 0.561.** Two queries fell from rank 1 to 2:
    - Marathi "Gateway of India" now loses to the adjacent Ferry Wharf listing by 0.0006.
    - "Bibi ka Maqbara" loses to Raudat Tahera, a Mumbai mausoleum.
- **Earlier regressions still present:** web test-split MRR 0.132 → 0.119 (long-description index), and two Marathi
  Discover queries that lose to generic town records.
- **Coverage is the main limit.** About half of the remembered places in the web set are not in the dataset.
- **Limits of the evidence.** There was no independent volunteer evaluation, and the no-match threshold could not be
  calibrated. Details: [`evaluation/README.md`](evaluation/README.md).

**Model calls and tokens** (`GET /api/audit/model-calls`; logged without query text):
- In total: about 1,000 calls and 2.30M tokens, as of 13:45 IST on 17 Dec.
- Document indexing: 1.95M tokens across all builds. Of that, the Mumbai build used 370,192 tokens: 521 new or changed
  texts, dry-run estimate about 340k, with 1,658 vectors reused.
- Experiments and evaluation: about 0.34M.
- Live searches: about 3.4k tokens (0.15%).
- Every build is dry-run for cost first and embeds only new or changed text. See [`docs/model_calls.md`](docs/model_calls.md).

**Limitations.** Coverage is partial (Mumbai and nationally). Local places with no open source are missing. Hinglish is
barely measured. Long memories dilute. OSM nearby-feature data is partial (325 of 461 map cells). The demo runs locally
and sessions are held in memory. See [`docs/limitations.md`](docs/limitations.md).

**Disclosures and open questions.**
- **Pre-start work.** Part of the implementation was written before the official start, and two early test requests
  were sent to the API. This is documented rather than hidden, and git history and timestamps are preserved.
- **Not yet confirmed.** Organizer approval is unresolved for:
  - that pre-start work;
  - Place Twin's use of stored vectors;
  - keeping vectors after the API window.

  See [`docs/organizer_questions.md`](docs/organizer_questions.md).

**Controls.** Feature switches: `PATA_FEATURE_TWIN`, `PATA_FEATURE_REFINEMENT`, `PATA_FEATURE_LOCATION_DETECTION` (set to `0` to turn off).
**Rollback.** Write `v20261217T063519Z` to `data/index/CURRENT` and restore `data/baseline/pata_before_mumbai_20261217.sqlite`.
**More detail:** [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md), [`docs/offline_mode.md`](docs/offline_mode.md),
[`docs/architecture.md`](docs/architecture.md).

## Credits
Data: Wikivoyage, Wikipedia, Wikidata, OpenStreetMap and Wikimedia Commons contributors. Software: FastAPI, NumPy, mwparserfromhell,
React, Vite, Leaflet. Model: BharatGen Param 2 Embedding. AI coding assistants were used to write code; none run inside the product.
