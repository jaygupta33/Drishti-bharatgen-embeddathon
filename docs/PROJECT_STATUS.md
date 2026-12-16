# Pata: current status and all known issues

Snapshot taken **16 Dec 2026, 21:30 IST** (about 3.5 hours into the hackathon; submission is due **17 Dec 2026, 18:00 IST**).
Every number below was measured on the running system or read from the database, index, logs or evaluation reports at that
time. Anything not tested is marked **not tested**.

Contents
1. [One-paragraph summary](#1-one-paragraph-summary)
2. [What Pata currently does](#2-what-pata-currently-does)
3. [Spec P0 acceptance checklist](#3-spec-p0-acceptance-checklist)
4. [All known issues](#4-all-known-issues)
5. [Recommended order of work until submission](#5-recommended-order-of-work-until-submission)

---

## 1. One-paragraph summary

Pata is a working local web app (FastAPI backend, React frontend, served at `http://localhost:8765`). Users describe a
place in English, Hindi, Marathi, Tamil or other languages, and get ranked real places from 8 Indian states. The only AI
model is BharatGen Param 2 Embedding. All three P0 workflows (**Discover**, **Recall**, **Place Twin**) run end-to-end on
real data and were demonstrated in the browser on 16 Dec. The main gaps:
- Retrieval quality is modest: Hit@5 = 0.50 on 30 team-written queries.
- A few generic "hub" records crowd the results.
- Clue facts for Recall are sparse because the OpenStreetMap enrichment is still running.
- The "no match" threshold is not calibrated.
- There is **no independent evaluation** yet: real volunteer queries are needed.
- Ablation (enriched vs source-only text) has not been run, and refinement has only been simulated.

---

## 2. What Pata currently does

### 2.1 The rule everything follows
- **One AI model only:** BharatGen Param 2 Embedding (`param2-embedding`), called from exactly one file,
  `backend/app/services/param2.py`.
- Everything else is ordinary code: SQL filters, geometry (Haversine, point-to-line/polygon distance), cosine similarity
  (a dot product), regex rules, and deterministic question ordering.
- No LLM, translation, vision or speech model, and no re-ranker. No BM25 fusion in the product; keyword search exists
  only as an **evaluation baseline**.
- Ranking is always: *user-confirmed filters → direct cosine over the eligible places → stable tie-break by id*. There is
  no second ranking stage.

### 2.2 Param 2 usage (verified live, not assumed)
- Endpoint `POST $PARAM2_API_BASE_URL/embeddings` (host kept out of the repository; set in `.env`), OpenAI-compatible, `{"model":"param2-embedding","input": str | [str]}`.
- **2048-dimensional** vectors, already L2-normalised; batch input works (Pata sends 16 per batch).
- No query/document task mode is documented. `input_type` is silently accepted, and Pata does not use it.
- The adapter does the following:
  - retries with backoff and honours `Retry-After`
  - turns 401/403 into a clear "key rejected" state
  - validates shape, finiteness and non-zero norm
  - caches **document** embeddings by `sha256(model + text)`, so unchanged records are never re-embedded
  - never caches user queries
- Every call is logged as purpose, count, tokens, latency and status. **Raw text is never logged.**

Calls so far (from the `model_calls` table):

| Purpose | Calls | Texts | Tokens |
|---|---|---|---|
| `index_documents` (building the index) | 115 | 1,832 | 293,728 |
| `evaluation_query` (54 seed queries, cached privately) | 54 | 54 | 1,336 |
| `query_discover` (live searches, incl. demo) | 15 | 15 | 303 |
| `query_recall` (live searches, incl. demo) | 14 | 14 | 245 |
| **Total** | **198** | **1,915** | **295,612** |

**Calls that make no model request:** Place Twin, Recall refinement, question choice, filters, distances, name lookup,
place details, the coverage page and feedback.

### 2.3 Data pipeline (what runs, in order)
All fetching happened **after 18:00 IST on 16 Dec**. Raw responses are cached under `data/raw/<source>/`, so every step
is resumable. Failed requests go to a retry queue.

| Step | Script | What it does | Result |
|---|---|---|---|
| 1 | `scripts/ingest/wikidata.py discover` | SPARQL for Indian Wikivoyage destinations, using the verified state class `Q12443800` + union territories `Q467745` | 1,731 destinations |
| 2 | `scripts/ingest/wikivoyage.py select/fetch/parse` | Picks the 40 longest destination pages per state for 8 states. Parses See/Do listings, lead and "Understand" sections with `mwparserfromhell` | 282 pages, 2,525 listings |
| 3 | `scripts/ingest/wikidata.py entities` | `wbgetentities` for coordinates, P31 class, elevation, images, labels and aliases in 16 languages | 916 entities |
| 4 | `scripts/ingest/wikipedia.py` | English Wikipedia intro for each linked place, with its revision id | 849 intros |
| 5 | `scripts/ingest/commons.py` | Commons image info, keeping only CC0 / Public Domain / CC BY / CC BY-SA, with author | 757 places with a photo |
| 6 | `scripts/ingest/osm.py` | Overpass queries in 0.1° cells around every place, for lakes, rivers, sea, waterfalls, peaks, forests and caves. Two servers (maps.mail.ru mirror, overpass-api.de), multi-pass retries | **Still running** (see issue B3) |
| 7 | `scripts/build_places.py` | Merges, dedupes (same Wikidata QID, or same normalised name within 300 m), classifies the category, places approximate points, computes three-state attributes, and writes one standardised text per place | 2,091 places |
| 8 | `scripts/audit.py` | Coverage/quality report + 20 random records for human review | `data/processed/audit_report.json`, `audit_sample.md` |
| 9 | `scripts/build_index.py` | Embeds the text of each searchable place, writes a versioned NumPy index and switches the `CURRENT` pointer atomically | Index `v20261216T130941Z`, 1,424 vectors |

**Dataset as built:**
- **2,091 places** in Maharashtra, Kerala, Karnataka, Tamil Nadu, Rajasthan, Uttarakhand, Himachal Pradesh and Goa.
- **1,424 "rich" (searchable)** places, with at least 160 characters of source text. That threshold was chosen on the
  dev split of the seed queries.
  - Per state: MH 279, KL 246, KA 222, TN 205, RJ 169, UK 130, HP 122, Goa 51.
- **667 "basic"** places: browse and name lookup only.
- Kinds of record: 282 destinations (towns or areas), 1,496 "See" listings, 313 "Do" listings (activities).
- Coordinates:
  - 1,423 from Wikivoyage listings and 353 from Wikidata.
  - **315 approximate**, placed at their town's centre and flagged everywhere in the UI. 170 of these are searchable.
  - 697 listings were dropped because they had no usable location.
- 6,017 non-English names and aliases for name lookup.
- Every text excerpt links to the **exact revision** it was taken from (Wikivoyage/Wikipedia `oldid`).
- Standardised place text: a fixed field order and per-field caps (listing 600, lead 600, Understand 500, Wikipedia 450/700
  characters). Length ranges from 211 to 1,521 characters, average 634.

**Three-state facts (yes / no / unknown).** Facts come only from structured sources, never from embedding similarity:
- the category (Wikidata P31 class or name keywords)
- Wikidata elevation (≥ 900 m → "hills = yes")
- once it finishes, OSM geometry

"No" is only asserted where the category settles it (a fort is "not a place of worship"). Geographic facts are
yes-or-unknown, because missing OSM data is not evidence that a feature is absent.

Current counts:

| Fact | Yes | No |
|---|---|---|
| worship | 435 | 741 |
| fort or palace | 120 | 1,056 |
| museum | 108 | 1,068 |
| cave | 30 | 1,146 |
| hills | 109 | — |
| lake | 101 | — |
| forest | 44 | — |
| waterfall | 41 | — |
| sea | 40 | — |
| river | 10 | — |

### 2.4 Search engine (backend)
- `retrieval.VectorIndex` loads the current index and drops any vector whose text changed. It builds an **eligibility
  mask** from confirmed filters:
  - origin + straight-line radius
  - category
  - state
- It then ranks by exact cosine (`vectors @ query`), using `lexsort` with a stable id tie-break, so results are reproducible.
- The result state is always **"possible candidates"**, because no calibration file exists (see B2). The UI therefore
  never claims a confident match.

### 2.5 The three workflows

**Discover** (default tab): "What kind of place do you want to experience?"
- Free text in any language, plus three one-click examples (Hindi, English, Marathi).
- Confirmed filters:
  - **From:** Anywhere / Use my location (browser GPS) / Known place… (name lookup with suggestions)
  - **Within (km, straight line)**
  - **Type of place**
  - **State**
- The result header says how many places passed the filters, e.g. *"Ranked … among 215 of 1424 indexed places"*.
- Each result card shows:
  - rank, photo or placeholder, name, category chip, town and state
  - straight-line distance, when an origin is set
  - "approximate location" badge where it applies
  - source excerpt with attribution
  - raw similarity score (labelled "not a probability")
  - **Details & evidence**, **Directions ↗** (Google Maps, only for exact coordinates) and **Find similar** buttons
- A Leaflet map with OpenStreetMap tiles shows numbered markers. Approximate places are dashed and pale. The map now
  zooms to every new result set.

**Recall**: "Describe what you remember. No name needed."
- Free-text memory, three examples, and an optional **"Region you remember"** dropdown. All indexed regions are always
  searched; the remembered region is a **view** you can switch to and back from.
- Takes the top **50** candidates (the pool) and keeps the query vector in memory only, for 30 minutes.
- **Narrow it down:** shows one question at a time from a fixed 10-question bank (worship, fort/palace, lake, river,
  waterfall, sea, hills, forest, cave, museum), in EN/HI/MR.
  - Only questions where at least one current candidate has a verified "yes" are shown.
  - Order follows the spec's formula: `coverage × 4p(1−p)`, or `0.5 × 4s(1−s)` for yes-only facts.
  - Each question shows real counts: *"12 verified yes · 0 verified no · 38 unknown (unknowns are never removed)"*.
- Answers are **Yes / No / Don't remember**, plus an **"I am certain"** box.
  - Only certain answers remove anything, and they remove only places with a **verified contradiction**.
  - Unknowns are never removed.
- An answered-questions list with **Undo last answer** and **Reset answers**.
- Each card shows its clue status (✓ matches, ✗ contradicts, ? unknown).
- **This is the place** and **None of these** buttons send anonymous feedback (mode, place, verdict; no query text). This
  feedback never changes the index.
- New today: when no questions are left, Recall says so instead of going silent.

**Place Twin**: "A place you like".
- Pick a reference place by name (suggestions include aliases). Optional **Same type only** filter, plus the same filters
  as Discover.
- Uses the reference place's **stored** Param 2 vector against all eligible places. The reference itself is excluded.
  **No model call.**
- The reference is shown on the map with a permanent label. The note says similarity *"does not prove similar cost,
  access, climate or crowds"*.
- If the reference is a basic (non-indexed) place, the API returns `reference_not_indexed` with a clear message.
- Verified example: Manali, within 300 km of Mumbai → Mahabaleshwar (152 km), Panchgani, Bhandardara, Igatpuri,
  Lonavala, Matheran.

### 2.6 Place details panel ("Details & evidence")
- Name, category and location.
- Licensed photo with author, license link and Commons file page.
- Directions (Google Maps) and OpenStreetMap links, both hidden for approximate places.
- **"Verified facts and what is unknown"** table: Yes / No / Unknown for every question, with the method (e.g.
  `wikidata P2044 elevation>=900m`) or *"no evidence in our sources"*. Also elevation and coordinates with their source.
- "Mapped features nearby" (OSM, straight-line distance). **Currently always empty**, because no landmarks exist yet.
- Source evidence quotes, each with source type, revision link, attribution, license and retrieval date.
- Other names (aliases with language tags).
- **"Exactly what text was embedded with Param 2"**: the full standardised text, for transparency.

### 2.7 Other pages and cross-cutting features
- **Privacy gate:** a disclosure must be acknowledged before the first search. Query text is never logged or stored.
  GPS stays in the browser and is used only for distance; it is never sent to the model.
- **Languages:** the UI is in English / हिंदी / मराठी. Queries can be in any language Param 2 handles; the text is sent
  unchanged.
- **About & coverage:**
  - what Pata is
  - the only-model statement
  - the live model-call audit
  - actual coverage counts
  - sources and licenses
  - privacy
  - known limitations
- **API failure behaviour:** a missing or rejected key returns `503 param2_unavailable` and the UI shows it. There is no
  fallback model. Browsing, lookup, filters, details and Place Twin keep working.

### 2.8 HTTP API (local)
- `GET /api/health`
- `GET /api/coverage`
- `GET /api/questions`
- `GET /api/places?q=`: exact → prefix → substring lookup over names and aliases
- `GET /api/places/{id}`
- `POST /api/search/discover`
- `POST /api/search/recall`
- `POST /api/search/refine`
- `POST /api/search/similar`
- `POST /api/compare`: two indexed places → raw whole-place cosine with a "not a percentage" note
- `POST /api/feedback`
- `GET /api/audit/model-calls`
- `POST /api/admin/reload`: localhost only; hot-swaps a new index

Search routes are rate-limited (30 per minute per IP; 10 per minute for feedback). CORS is allowed only for the Vite dev
server. The server sends the built frontend as a single-page app, and `index.html` is sent `no-cache`.

### 2.9 Evaluation tooling
- `scripts/evaluate.py` reports:
  - Hit@1/5/10 and MRR for **Param 2** and a **keyword-overlap baseline**
  - results split by language, query origin and dev/test split
  - latency
  - optional `--ablation` (source-only texts), `--refine-sim` (labelled *simulated*) and `--calibrate` / `--write-calibration` (dev split only)
- Query vectors are cached privately in `evaluation/private/` (gitignored). Only summary reports are committed.
- The seed set has 54 queries, written by the AI coding assistant **before any data was fetched**:
  - 30 have an answer in the corpus and 24 do not
  - languages: English 11, Hindi 9, Tamil 4, Hinglish 4, Marathi 2 among the in-corpus queries
  - targets were resolved by hand in `evaluation/dev_seed/manual_resolutions.json`
- `evaluation/README.md` explains how to collect real volunteer queries, including consent.

**Latest results** (n = 30 in-corpus; dev + test splits combined):

| System | Hit@1 | Hit@5 | MRR |
|---|---|---|---|
| Param 2 direct cosine | 0.133 | 0.500 | 0.281 |
| Keyword baseline | 0.167 | 0.400 | 0.280 |

- Latency: median 78 ms, p95 170 ms.
- Simulated refinement never removed the correct place.

### 2.10 Tests and operations
- `pytest`: 8 unit tests pass. They cover haversine, geometry, bbox, classification, refinement, question ordering
  determinism, ranking and filters, and the unconfigured client.
- `backend/tests/integration_fixture.py` checks every route against fixture data with a stub embedder that exists only
  inside the test.
- `scripts/serve.sh` starts uvicorn on `127.0.0.1:8765` and writes `data/server.pid`; the log is `data/server.log`.
- `scripts/run_pipeline.sh` runs the whole data pipeline.
- Git: 8 local commits on `main`. **No remote** has been configured.
- The API key lives only in `.env` (chmod 600, gitignored). It was checked and is absent from the source, the built
  frontend and git history.

---

## 3. Spec P0 acceptance checklist

| Spec acceptance item | Status | Evidence / gap |
|---|---|---|
| Small real, licensed, coherent dataset; attribution; coverage shown | ✅ Done | 2,091 places, revision-linked sources, licensed photos, About page counts |
| Real Param 2 query + document calls; ≥ 2 languages measured | ✅ Done | 198 logged calls; per-language metrics (tiny n) |
| Discover & Recall: free text, real ranking, evidence, map; honest no-match and API failure | ⚠️ Partial | Ranking, evidence and map work; API failure state done. **No-match cannot trigger** until calibrated (B2) |
| Place Twin: excludes reference, respects filters | ✅ Done | Verified in browser and API |
| Clues: Yes/No/Don't remember, undo, unknowns kept, no similarity-as-truth | ✅ Done | Verified in browser; facts are sparse (F1) |
| Tentative region can be relaxed; no silent exclusion from free text | ✅ Done | Region is a switchable view; free text never becomes a filter |
| Optional GPS; labelled straight-line distance; Google Maps links | ⚠️ Partial | Distance labels and links verified. **GPS flow not tested** in the browser |
| Responsive mobile/desktop UI, keyboard accessibility | ❌ Not tested | CSS has a 860 px breakpoint; no mobile or keyboard test done (B7) |
| Independent evaluation: keyword vs Param 2 vs enriched vs refinement; language counts; failure cases | ❌ Not done | Only AI-written seed queries; no ablation; refinement only simulated (B1, B4) |
| No hidden model, re-ranker or secrets; no fabricated data | ✅ Done | Single adapter; key not leaked; numbers come from logs |
| README documents everything | ⚠️ Partial | Exists, but some statements are now wrong (Doc1–Doc4) |
| Code + short evaluation submitted on time | ❌ Not done | No remote, no submission yet (B8) |

---

## 4. All known issues

Severity:
- **Blocker:** must be resolved, or honestly disclosed, before submission.
- **High:** clearly hurts the demo or results.
- **Medium:** noticeable or a risk.
- **Low:** polish.

### 4.1 Submission blockers

**B1. No independent evaluation queries (Blocker).**
- All 54 evaluation queries were written by the AI coding assistant. The spec requires queries from people who have not
  read the sources (limitations 16–18).
- Impact: none of the current metrics count as independent evidence.
- Fix: collect 40–60 real memories and needs from volunteers, ideally in Hindi, Marathi, Tamil and Hinglish, following
  `evaluation/README.md`. **This needs people; it cannot be generated.**

**B2. The no-match threshold is not calibrated (Blocker).**
- With no `calibration.json`, every result is "possible candidates". Out-of-corpus queries return look-alikes instead
  of "not in our index".
- Seen in the demo: the English Recall example (*an island palace in a lake*) points at Udaipur's Lake Palace. That
  place is not indexed; Udaipur's Jag Mandir isn't either, and the only "Jag Mandir" is a basic record in Kota. Pata
  showed a houseboat in Karnataka instead.
- Fix: run `scripts/evaluate.py --calibrate --write-calibration` on the **dev** split once enough in- and out-of-corpus
  queries exist, freeze it, then report on the test split. If the sample stays small, keep the honest "possible
  candidates" wording; the spec allows this.

**B3. OpenStreetMap enrichment is unfinished and may not finish in time (Blocker for the "enriched" claims).**
- Pass 1 of 8 has run for about 3.5 hours: 290 of 461 cells, 25,559 features fetched so far, 22 cells failed. Both public
  Overpass servers keep returning HTTP 504.
- `osm_features.jsonl` is only written **at the end of a pass**. As a result:
  - 0 landmarks, and 0 places matched to OSM
  - no OSM aliases
  - no geometry-based lake/river/sea/waterfall/forest facts
- Impact:
  - the "Mapped features nearby" section is always empty
  - Recall runs out of questions quickly (F1)
  - the enrichment ablation cannot be run (B4)
- Fix options:
  1. Let it run, then rebuild. Cached cells are not re-fetched, and only changed texts are re-embedded.
  2. Add a "build from what is cached now" mode, so partial enrichment can ship.
  3. Accept a smaller OSM scope and disclose it. The spec's fallback gate allows this: "ship sourced Wikivoyage/Wikidata
     first and fewer geographical clues".

**B4. No ablation and no real refinement sessions (Blocker for the evaluation section).**
- `--ablation` (enriched vs source-only text) has not been run. It is meaningless until OSM finishes.
- Refinement has only been simulated; the spec asks for a few real sessions, reported separately from simulation.
- Fix: after B3, run `evaluate.py --ablation --refine-sim`, and record 5–10 real Recall sessions with volunteers.

**B5. Still using the limited API key.**
- About 296k tokens used so far. The unlimited key promised for the hackathon has not been put in `.env`.
- Impact: re-indexing after OSM (only changed texts), the ablation (≈1.4k extra documents) and volunteer queries all
  need quota.
- Fix: paste the new key into `.env`, then restart the server.

**B6. Organizer questions not sent or answered.**
- `docs/organizer_questions.md` lists 8 questions. The most important:
  - **Q3:** may Place Twin compare stored document vectors? The spec (§6) says not to assume this. Because the API has no
    task mode, re-embedding the stored text would give the same vector, but this still needs confirmation.
  - **Q6:** may vectors be kept after the deadline, for offline judging?
  - **Q5:** may anything be fetched before 18:00?
- Fix: send them via the official Techfest Doubt section.

**B7. Mobile, keyboard and GPS not tested.**
- These are acceptance items. Only desktop Chrome at about 1244 × 492 px was exercised.
- Fix: test at about 375 px wide, tab through every control, and try "Use my location" in a browser.

**B8. Nothing submitted yet; no remote repository.**
- Code is only in a local git repo. The README, limitations and evaluation summary need a final pass.
- Fix: pick the submission channel and push or upload before 18:00 IST on 17 Dec, leaving a buffer.

**C1. Compliance: code was written before the official start (Blocker to disclose).**
- The spec says *"begin implementation after the permitted start"*. Code was written before 18:00 IST on 16 Dec at the
  team's direction. **All data fetching and all bulk Param 2 use happened after 18:00.**
- Fix: disclose this, or confirm with organizers (Q5) that it is allowed.

### 4.2 Retrieval quality

**R1. Hub records crowd unrelated queries (High).**
Measured across the 54 cached evaluation query vectors (top 10 each, no new model calls):

| Record | Appears in top 10 of | Note |
|---|---|---|
| Pine forest (Ooty) | **18 / 54** queries | short, generic, approximate location |
| Pillar Rocks (Kodaikanal) | 12 / 54 | |
| Dharmashala & Meditation Hall | 10 / 54 | |
| 2-3 hr walk to Chichim | 9 / 54 | "Do" listing |
| Vizhinjam Harbour, Ettumanoor | 7 / 54 each | |

- Impact: about 1 in 3 queries shows "Pine forest" regardless of what was asked. It even ranked first for the Hindi
  Recall example.
- Fix options:
  - All must be tuned and verified on the **dev split only**.
  - (a) A text-quality rule beyond length, e.g. require the listing to name a specific feature.
  - (b) A mathematical hubness correction (mean-centring the vectors, or CSLS). This changes the score for every result,
    so it should be treated like organizer question 2 before shipping.
  - (c) Down-weight or exclude approximate-location "See" listings from Recall.

**R2. Activity listings out-compete places; whole towns are under-represented (High).**
- Share of the 540 top-10 slots vs share of the index:

| Record kind | Share of index | Share of top-10 slots |
|---|---|---|
| "Do" listings (e.g. *Take a Walking Tour*, *Stay at a Houseboat*) | 15% | 23% |
| Destinations (towns, e.g. Manali) | 20% | 3.7% |

- Seen in the demo: a Tranquebar walking tour ranked #1 for *"a quiet place near Mumbai with a waterfall and trekking"*.
- Fix: a confirmed "Kind" filter (place / activity / town), or separate Discover (towns + places) and Recall (specific
  sites) defaults. Measure on dev first.

**R3. Accuracy is modest, and the reported numbers are slightly optimistic (High).**
- Hit@1 is 0.133 and Hit@5 is 0.50 (n = 30). Keyword overlap beats Param 2 on English Hit@1.
- The 160-character threshold was chosen on the dev split, but the headline numbers combine dev and test. They are
  therefore a little optimistic.
- Fix: report test-split numbers separately, and say plainly that n is tiny.

**R4. Location words in the query are not used (Medium; by design, but surprising).**
- *"Near Mumbai"* or *"maybe in Rajasthan"* in the text does nothing unless the user sets the filter. The spec forbids
  silently turning free text into hard filters.
- Seen in the demo: without filters the Hindi Discover example returned Tamil Nadu and Kerala places. With From =
  Mumbai, 150 km it worked.
- Fix: within the spec, either a P1 "we noticed 'Mumbai' – apply as filter?" chip (regex, needs user confirmation) or a
  UI hint pointing at the filters.

**R5. Coverage gaps (Medium).**
- Ajanta, Haji Ali, Murud-Janjira, Shaniwar Wada, Sinhagad, Jog Falls, Hampi's Vittala Temple, Key Monastery, Fort
  Aguada, Gommateshwara, Valley of Flowers and Udaipur's Lake Palace are **not indexed**. Selection took only the 40
  longest Wikivoyage pages per state.
- They are deliberately kept as no-match tests rather than added by hand.
- Fix: widen page selection (P1), if quota and time allow.

### 4.3 Recall and refinement

**F1. Clue facts are sparse, so questions run out quickly (High).**
- Facts come only from category, name keywords and elevation (counts in §2.3). For example, only 10 places are "river =
  yes" and 40 are "sea = yes".
- Mahabaleshwar's own text mentions "thundering waterfalls", yet its waterfall fact is *Unknown*: text is never mined for
  facts.
- Seen in the demo (Marathi sea-fort memory): one certain answer, "fort = yes", removed 20 places, leaving 30.
  Suvarnadurg went from #9 to #5. Then **no questions were left**: every "sea = yes" place was a non-fort, and the 5
  forts, Suvarnadurg included, have unknown sea status.
- Fix:
  - Mainly B3 (OSM geometry).
  - Optionally, rule-based phrase matching on source text, e.g. "waterfall" in the listing → yes, with method
    `source_text_keyword`. That carries a false-yes risk (e.g. "no waterfall here"), so it should only assert yes, show
    the excerpt as evidence, and be audited.

**F2. Two of the three Recall examples give weak or wrong-looking results (High for the demo).**
- The English example's target isn't indexed (B2).
- The Hindi example (*"temple on a hill with a big lake below, maybe Rajasthan"*) gets "Pine forest" first (R1), and its
  "Rajasthan" hint is only used if the region dropdown is set.
- Fix: replace them with honest examples whose targets are indexed, or relabel one as "an example of something not in
  our index".

**F3. The pool is fixed at 50 (Medium).**
- Refinement can only reorder or remove within the first 50 cosine results. A target ranked #51 can never be reached by
  answering questions.
- Fix: a larger pool (e.g. 200) costs nothing extra (no model call). Check the effect in the refinement simulation.

**F4. "No" answers to geographic questions can only remove verified "yes" places (Low; by design).**
Geographic facts are yes-or-unknown, so "No, there was no lake" removes only places with a verified lake. This is
correct, but users may expect more to disappear. The UI shows counts, which helps.

### 4.4 Data

**D1. 315 approximate coordinates, 170 of them searchable (Medium).** These sit at the town centre. They are flagged, get
no directions link and no OSM facts, but on the map they can look like real positions to a casual viewer.

**D2. 697 listings dropped (Medium).** They had no coordinates and their town's listings were too spread out (more than
15 km apart) to place them safely.

**D3. 667 basic places can't be searched or used as Place Twin references (Medium).** Name lookup suggests them anyway,
and Twin returns "reference_not_indexed". Fix: mark them as "browse only" in the suggestion list.

**D4. Half of the searchable places have no photo (Low).** 716 of 1,424 show the placeholder. Only reuse-licensed
Commons images are used, as the spec requires.

**D5. Categories come from keyword rules and may be wrong (Medium).**
- 754 places are categorised by name keyword; 387 of the searchable places are generic "attraction" or "activity".
- One error was found and fixed ("Niyamasabha Mandiram" was tagged as a temple). Others are likely.
- The 20-record audit sample (`data/processed/audit_sample.md`) has **not been reviewed by a human**.

**D6. Duplicates across differently-named records are not measured (Low).** Dedupe merges only on the same QID or the
same normalised name within 300 m (19 merges). Pairs like a destination and its own main sight under a different name
can both appear.

**D7. Wikidata evidence links point to the item page, not a revision (Low).** Text sources are revision-pinned; Wikidata
facts are not.

**D8. An early commit contains the raw Wikivoyage dump (Low).** `data/processed/wv_pages.jsonl` (CC BY-SA text) is in one
early commit; it is untracked now. Licensing is fine, but it bloats history. Optionally rewrite history before
publishing the repo.

### 4.5 User interface

**U1. Scrolling the page over the map zooms the map instead (Medium).** This happened repeatedly during the demo and made
the map look broken. Fix: enable scroll-wheel zoom only after the map is clicked or focused.

**U2. External tiles and images reveal the user's IP to OSM and Wikimedia (Low/Medium).**
- Map tiles load directly from `tile.openstreetmap.org`, and photos from `upload.wikimedia.org`.
- The privacy note doesn't mention this.
- OSM's tile policy also discourages heavy use from public apps.
- Fix: one line in the privacy text, plus a tile proxy or cache if the app is deployed.

**U3. Raw similarity numbers are shown, e.g. "similarity 0.668" (Low).** It is labelled "not a probability", but judges or
users may still read it as a confidence. Consider showing it only in the details panel.

**U4. Lint warnings (Low).** `oxlint` reports two `set-state-in-effect` warnings, at `frontend/src/components/FilterBar.tsx:29`
and `frontend/src/components/PlaceDetail.tsx:14`. They are harmless today.

**U5. `frontend/README.md` is still the Vite template text (Low).**

**Fixed today (16 Dec, commit `c311bf0`):**
- The map sometimes didn't zoom to new results. It now re-fits on every result set and on container resize.
- The browser kept a stale `index.html` after a rebuild; it is now served `no-cache`.
- Recall went silent when no questions remained; it now shows a message. That message has **not been seen in the
  browser yet**.

### 4.6 Backend and operations

**O1. Sessions and rate limits live in memory (Medium for deployment).**
- Run one server process only.
- A restart drops Recall sessions; the UI gets a 410 "session expired" and must search again.
- Behind a reverse proxy, every user would share one IP, and so one rate-limit bucket.

**O2. No deployment and no supervisor (Medium).**
- The server is started by hand (`scripts/serve.sh`) on localhost.
- There is no HTTPS and no public link. A live link is optional in the spec; if one is wanted it needs a host, which is
  the team's decision.

**O3. Running the pipeline as documented does not reproduce the dataset (Medium).**
- `scripts/run_pipeline.sh` and the README default to `PER_STATE=15`.
- The real dataset was built with **40** per state.
- Fix: change the default to 40, or document the exact command used.

**O4. OSM output only appears at the end of a full pass (Medium).** See B3. A "build from cache" flag would allow partial
enrichment.

**O5. Thin test coverage (Low/Medium).**
- 8 unit tests and a fixture route test.
- No frontend tests and no CI.
- Search quality is covered only by the evaluation script.

**O6. Leftover empty package `backend/app/routes/` (Low).**

**O7. The feedback flow ("This is the place" / "None of these") was not tried in the browser (Low).** The `feedback` table
has 0 rows.

### 4.7 Documentation that is now wrong or stale

| # | Where | Problem |
|---|---|---|
| Doc1 | README, "What it does" | Says each result shows *"mapped nearby features with straight-line distances"*. Currently none exist (B3) |
| Doc2 | README, pipeline knobs | `PER_STATE=15`, but the data used 40 (O3) |
| Doc3 | README, Param 2 usage | Says 115 calls / 293,728 tokens. That is indexing only; the total is now 198 calls / 295,612 tokens |
| Doc4 | `docs/limitations.md` #8 | Implies OSM `name:*` aliases are in use; none are, because OSM isn't merged yet |
| Doc5 | README, results | Headline metrics mix the dev split (used for tuning) with test (R3) |

---

## 5. Recommended order of work until submission

1. **Now:** put the unlimited key in `.env` (B5). Send the organizer questions (B6), including the pre-start disclosure (C1).
2. **Start volunteer collection immediately** (B1). It takes the longest and only people can do it.
3. Fix the demo-visible problems:
   - Recall examples (F2)
   - map scroll capture (U1)
   - "browse only" label in name suggestions (D3)
   - pipeline default (O3)
4. On dev only, try a fix for hubs and activity listings (R1, R2), and keep it only if dev metrics improve.
5. When OSM finishes, or at a cut-off of about **06:00 IST, 17 Dec**, build from whatever is cached (B3/O4):
   - rebuild places
   - re-index (only changed texts)
   - run `--ablation --refine-sim`
6. With volunteer data:
   - calibrate on dev and freeze (B2)
   - report test split, per language, with n (R3)
   - record 5–10 real refinement sessions (B4)
7. Mobile, keyboard and GPS pass (B7). Fix the documentation (Doc1–Doc5).
8. **Feature freeze by about 15:00 IST, 17 Dec**, then package and submit with a buffer (B8).
