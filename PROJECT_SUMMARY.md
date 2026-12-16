# Pata: project summary (done and to do)

*Written 17 Dec 2026, ~02:40 IST. Deadline: 17 Dec 2026, **18:00 IST**, when API access also ends. Feature freeze is
planned for about **15:00 IST**.*

Pata is a BharatGen Embeddathon 2026 entry. It helps people find public places in India by **describing** them, in
English, Hindi, Marathi, Tamil or Hinglish. **BharatGen Param 2 Embedding is the only AI model.** Everything else is
ordinary code (filters, geometry, cosine similarity, deterministic rules) and openly licensed data.

Detailed documents:
- [`README.md`](README.md)
- [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md)
- [`docs/param2_capability_evaluation.md`](docs/param2_capability_evaluation.md)
- [`evaluation/README.md`](evaluation/README.md)
- [`docs/model_calls.md`](docs/model_calls.md)
- [`docs/organizer_questions.md`](docs/organizer_questions.md)

---

## 1. What has been done

### 1.1 Product (working, served locally at http://127.0.0.1:8765)
| Feature | What it does | State |
|---|---|---|
| **Discover** | Finds places to visit from a description, plus confirmed filters: origin (GPS or a known place), straight-line radius, type, state, place kind, map area | Live, tested |
| **Recall** | Finds a place you remember but can't name. Searches all regions by default; the remembered region is a switchable view. Yes / No / Don't-remember questions use only verified facts, and unknowns are never removed. Undo and reset | Live, tested |
| **Long Memory Search** (new) | Recall accepts multi-paragraph memories up to 5,000 characters. Shows a live character and token meter and the exact token count after each search. Inputs that reach Param 2's 2,048-token limit are **refused with a request to shorten, never silently truncated**. Long memories get a tip to put distinctive place details first | Live, tested |
| **Place Twin** | Places similar to one you know, using its stored vector (no new model call) | Live, tested, can be switched off |
| Location detection | A state or town named in the text is *suggested* ("Search near X?") and applied only on click | Live, tested |
| Place details | Source excerpt with revision link and licence, a yes/no/unknown fact table, nearby OSM features, licensed photo, OSM and directions links | Live |
| Honest results | Results are always shown as "possible candidates", because the no-match threshold could not be calibrated reliably | Live |
| UI | English, Hindi and Marathi interface. Keyboard and focus handling, mobile widths, map zoom only after a click, privacy notice before the first search | Browser-checked (not on a real phone) |
| Organizer switches | `PATA_FEATURE_TWIN`, `PATA_FEATURE_REFINEMENT`, `PATA_FEATURE_LOCATION_DETECTION` | Tested |
| No-API behaviour | Searches show "Param 2 unavailable" with no fallback model. Browsing, lookup, details and Twin keep working | Tested |

### 1.2 Data
- **Sources:** Wikivoyage, Wikipedia, Wikidata, OpenStreetMap and Wikimedia Commons, all openly licensed, with licence
  and revision stored per source.
- **States:** Maharashtra, Kerala, Tamil Nadu, Rajasthan, Karnataka, Uttarakhand, Himachal Pradesh, Goa.
- **Live index** (`v20261216T164408Z`): **1,246 searchable places**.
- **Database:** 2,770 places, of which 1,906 have enough text to be searchable (rich) and 864 are browse-only. It also
  holds 14,471 names and aliases in several languages.
- **Coverage expansion:**
  - The systematic Wikidata search (state × category) now saves results as they arrive and falls back to one query per
    district when a query times out.
  - 242 more places were selected tonight, mainly Karnataka (40 → 150) and Goa (0 → 39). No earlier place was dropped.
    Their downloads are running.
- **Text in other languages:** Hindi, Marathi and Tamil Wikipedia intros were downloaded (2,350). Tested, they gave no
  gain, so they are not used for search.

### 1.3 Param 2 capability work (all measured on the competition endpoint)
| Experiment | Result | Decision |
|---|---|---|
| **Query instruction** (documented `"Retrieve text based on user query."`) | Dev MRR 0.352 → 0.489. **Held-out Hit@5 0.200 → 0.433, MRR 0.148 → 0.276**. Generic "hub" records appear less often | **Adopted in production** (fixed on dev before held-out) |
| **Context length** | Limit is 2,048 tokens. Longer input returns HTTP 200 but is **silently truncated** | Recall refuses inputs that reach the limit |
| **Needle in a haystack** (synthetic, 5 languages) | One detail is found well above chance at every length, but its weight fades as text grows. Tamil and Hinglish queries are weakest | Informs description length and memory guidance |
| **Description length** (60-place pilot) | ~1,024-token source-backed descriptions: dev MRR 0.488 → 0.553; **held-out 0.210 → 0.335** (17 queries better, 6 worse; Hindi 0.19 → 0.46). 128 tokens is worse; 1,800 adds nothing | Chosen; **full index not built yet** (see §2) |
| **Dimensions** 2048/1024/512/256 (no API calls) | Every smaller size loses accuracy, Marathi most. Memory and speed don't matter at this scale | **Keep 2048** |
| **Long vs short memories** (synthetic) | Surrounding a real memory with ~300 tokens of unrelated personal narrative cuts MRR 0.36 → 0.04–0.12 | Honest UI guidance; no workaround is allowed under the rules |

### 1.4 Evaluation
- **Seed set:** written by the team before any data was fetched.
- **Web-sourced set web_v1.1:**
  - 72 records (Recall 54, Discover 13, Twin 5) paraphrased from public travelogues and forum posts in Hindi, Marathi,
    English and Tamil, with names masked and leakage checked.
  - The dev / validation / test splits are fixed.
  - Labels are provisional, and the queries are model-written paraphrases, **not** first-hand user queries.
- **Coverage-aware reporting** (with the instruction, 68 answerable web queries; how often the right place is in the
  top 5):
  - Coverage: 0.397 of target places are in the index.
  - Of the targets that are in the index, 0.370 are found.
  - End to end, 0.147 are found.
- **Failure analysis** of all 38 failed web Recall queries (baseline):

  | Cause | Count |
  |---|---|
  | Place missing from the dataset | 21 |
  | Browse-only | 5 |
  | Thin description | 5 |
  | Ambiguous label | 4 |
  | Generic record winning | 1 |
  | Language | 1 |
  | Out of coverage | 1 |

  **Coverage and description quality are the main limits.**
- **Expansion index (1,906 places, short descriptions):** coverage rose to 0.515, but end-to-end accuracy did not
  improve, so it was **not activated**.

### 1.5 Compliance and security
- One model adapter: `backend/app/services/param2.py`. It sends only the documented request fields, and every call is
  logged with its purpose and token count; raw queries are never logged.
- Ranking is unchanged: confirmed filters → Param 2 → direct cosine → stable ID tie-break. No re-ranker, fusion or
  second model.
- The API key exists only in the server `.env`, never in git or the frontend; a test checks both.
- GPS is never sent to the model.
- **Disclosed:** code was written before the official start, and a two-request API smoke test ran at 16:57 IST. Git
  history is unmodified. Organizer clarification has been requested but **not received**.
- **Token use:** about 982k tokens in total (index builds 638k, capability experiments about 340k).

### 1.6 Engineering
- Backend: FastAPI, SQLite, NumPy. Frontend: React 19, Vite, TypeScript, Leaflet.
- **27 automated tests pass.**
- 26 commits, with history preserved.
- Index versions can be rolled back: the older index stays on disk and `CURRENT` decides which one is live.

---

## 2. What is still to do

### 2.1 In progress now (background)
1. Downloading Wikipedia intros and Commons photos for the 242 new places.
2. Downloading full English Wikipedia articles, which the ~1,024-token descriptions need. About half are done.

### 2.2 Next steps, in order
| # | Step | Notes |
|---|---|---|
| 1 | Rebuild the place records with the new places | No API cost |
| 2 | Write ~1,024-token descriptions into a **copy** of the database (`scripts/apply_long_descriptions.py`) | The live database and app are untouched |
| 3 | Build a **candidate** index (`build_index.py --no-activate`), dry-run cost estimate first | **About 1.2M+ tokens**, more than everything used so far. **Needs confirmation that the key's limit can absorb it**; running out would also stop live searches |
| 4 | Evaluate the candidate against the production baseline: seed and web sets, dev and held-out, coverage-aware | |
| 5 | Activate it only if end-to-end results improve, then restart the server | Otherwise keep the current index and document why |
| 6 | Final results update in README, `docs/PROJECT_STATUS.md` and `evaluation/README.md` | Partly done |

### 2.3 Before submission (by ~15:00 IST freeze)
- Final test run and a manual browser walkthrough of Discover, Recall (short and long memory) and Twin.
- Submission package: README, docs, evaluation files and a demo walkthrough (optionally a GIF).
- **Team actions:**
  - Send `docs/organizer_questions.md` to the organizers.
  - Put the final competition key in `.env` if a new one is issued.
- Optional: a real-phone check (touch, pinch zoom).

### 2.4 Known open limitations (documented, not fixable before the deadline)
- **No independent user evaluation.** All web queries are paraphrases written with model help.
- **Hinglish is effectively unmeasured:** no natural Hinglish travel text was found on readable public sites.
- **No-match calibration is unreliable** (too little dev data), so results stay "possible candidates".
- **Coverage gaps remain.** About half of the remembered places in the web set are not in the dataset.
- **Long, rambling memories retrieve poorly.** Only user guidance is possible without other models.
- **Partial OSM data:** 325 of 461 map cells, because the public servers were overloaded.
- **Local demo only.** No deployment, and sessions are held in memory.
- **History not rewritten:** the endpoint hostname (not a credential) remains in two early commits.
