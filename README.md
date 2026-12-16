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

Every result shows its source excerpt (with revision link and license), mapped nearby features with straight-line distances,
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
.venv/bin/uvicorn backend.app.main:app --port 8765     # serves API + built frontend at http://localhost:8765
# dev UI with hot reload: (cd frontend && npm run dev)  → http://localhost:5173 (proxies /api to :8765)
.venv/bin/python -m pytest -q backend/tests
```
Environment variables: `PARAM2_API_BASE_URL`, `PARAM2_API_KEY`, `PARAM2_MODEL_ID` (default `param2-embedding`),
`PARAM2_BATCH_SIZE` (16), `PATA_CONTACT` (sent in the User-Agent to Wikimedia/OSM, as their policies ask).
Pipeline knobs: `STATES="Maharashtra,Kerala"`, `PER_STATE=15`, `OSM_LIMIT=<cells>`.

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
Query text is not logged or stored. Recall sessions keep only the query vector in memory (30 min). GPS is optional, used only for
distance filtering and never sent to the model. Feedback is anonymous and never changes the index. Public places only.

## When the API is unavailable or expired
New Discover/Recall searches return an explicit "Param 2 unavailable" state. **No fallback model.** Browsing, name lookup,
filters, place details and Place Twin (stored vectors) keep working, if organizers allow us to keep the vectors.

## Current status and measured results
_Updated only from real runs._ See [`docs/limitations.md`](docs/limitations.md), `data/processed/audit_report.json`, `evaluation/results/`.

## Credits
Data: Wikivoyage, Wikipedia, Wikidata, OpenStreetMap and Wikimedia Commons contributors. Software: FastAPI, NumPy, mwparserfromhell,
React, Vite, Leaflet. Model: BharatGen Param 2 Embedding. AI coding assistants were used to write code; none run inside the product.
