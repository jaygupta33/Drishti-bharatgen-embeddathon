# Pata: project status

*Updated 16 Dec 2026, ~22:50 IST, during the final development phase. Deadline: 17 Dec 2026, 18:00 IST (API access ends at
the same time). Feature freeze planned for about 15:00 IST on 17 Dec.*

Status labels used throughout:
- **Tested:** implemented, with automated tests and/or a live API check.
- **Built, untested:** implemented but not yet exercised end-to-end (for example, not in a browser).
- **Proposed:** not implemented.
- **Blocked:** cannot proceed without someone else.
- **Simulated:** numbers come from simulated inputs and are labelled as such.
- **Independently evaluated:** measured on data from people outside the team. **Nothing is in this category yet.**

The full issue list from 21:30 IST (B1–B8, C1, R1–R5, F1–F4, D1–D8, U1–U5, O1–O7, Doc1–Doc5) is in this file at commit
`e92e506`. §4 gives each item's current state.

## 1. Summary
Pata finds public places in 8 Indian states from a description, using **only BharatGen Param 2 embeddings** and direct cosine
over user-confirmed filters. It has three modes: Discover (what to visit), Recall (a place you remember but can't name) and
Place Twin (places like one you know). The index holds 2,091 places, 1,260 of them searchable. On a new web-sourced
evaluation set made from paraphrased public travelogues, **Recall finds the exact place in the top 5 for about 1 query in
7, and half of the remembered places are not in the dataset at all**. Twin and Discover do better. No volunteer evaluation
exists. The no-match threshold could not be calibrated.

## 2. Compliance (see `docs/organizer_questions.md`)
- Param 2 is the only model. There is one adapter (`backend/app/services/param2.py`), and every call is listed in `docs/model_calls.md`.
- Ranking is unchanged: confirmed filters → Param 2 → direct cosine → stable id tie-break. No fusion, CSLS, centering or re-ranking.
- **Pre-start activity, disclosed and not hidden:** code was written from about 16:49 IST. A **two-request API smoke test**
  (one short test sentence plus `/models`) ran at 16:57 IST, before the 18:00 start. All data fetching began at 18:00:27,
  and all logged Param 2 calls came after 18:17. Git history is unmodified. **Organizer clarification has been requested
  but not received; compliance is not confirmed.**
- Disable switches: `PATA_FEATURE_TWIN`, `PATA_FEATURE_REFINEMENT`, `PATA_FEATURE_LOCATION_DETECTION`. When a switch is off,
  the API returns 403 `feature_disabled`, and the UI hides the feature, using the `features` map from `/api/health`.
- The key lives only in the server `.env` (chmod 600, git-ignored). A test checks the repo and the frontend bundle for credentials.
  The competition endpoint host was removed from tracked docs, but it appears in two earlier commits (`6bbc4ba`,
  `e92e506`). It is a hostname, not a credential, and history was not rewritten.

## 3. What was done in this phase
| Area | Item | Status |
|---|---|---|
| OSM | `osm.py --build-from-cache`: validates responses (Overpass "remark" errors are rejected), dedupes by type/id, writes atomically under an fcntl lock, keeps per-cell status. **31,125 features from 325/461 cells**. Background passes continue | Tested (unit test with a duplicate, a partial "timed out" response and a corrupt file) |
| OSM | Facts never computed for approximate coordinates. Missing OSM data stays unknown | Tested |
| Text | Standardized whole-place text: logistics (prices, hours, phones, URLs) removed, elevation added. **No OSM sentence** (dev decision B ≥ C). Re-embedding only for changed text hashes | Tested (rebuild cost 0 tokens) |
| Records | `record_kind` = destination / place / activity (deterministic rules, incl. imperative "Do" listings) | Tested |
| Eligibility | ≥160 chars source text (earlier) + **rule D1** (approximate position and no Wikidata → browse-only, 164 records). Chosen on dev splits; no blacklist | Tested |
| Facts | Conservative negatives (a fort can contain a shrine; islands, beaches, hills and forts can contain caves) | Tested |
| Kind filter | Visible select: places + towns (default) / all / towns / attractions / activities | Tested + browser-checked |
| Map area | "Search this map area": bbox as a confirmed filter, shown as a removable chip | Tested + browser-checked |
| Location detection | Deterministic state and town dictionary (EN/HI/MR/TA plus aliases), Marathi attached suffixes, uncertainty words. Offered as "Search near X?" and applied only on click | Tested (unit + live) |
| Recall | Pool size 50/100/200 experiment (simulated); default 200 (dev). Questions remain deterministic | Simulated + tested |
| Twin | Browse-only places marked and unselectable in the reference picker | Browser-checked |
| Map/UX | Wheel zoom only after click/focus; dashed uncertainty circle and no directions link for approximate places; cosine moved to "Ranking details"; GPS success/denied/unavailable/timeout messages; dialog focus moved, trapped and restored; status/alert roles | Browser-checked |
| Privacy | Notice says map tiles and Wikimedia photos expose the IP to those providers. Uvicorn access log disabled, so `?q=` name lookups are not logged | Tested (log checked) |
| Calibration | Cautious wording unless calibration is marked reliable | Tested |
| Fixes from walkthrough | Header showed "Searching 0 places" right after a server restart (index loaded lazily); untranslated "Known place…" and coverage line in HI/MR; unknown `/api/*` routes returned the HTML shell | Fixed + tested |
| Evaluation | **Web-sourced set v1:** 58 records from 33 public pages (Hindi 23, Marathi 29, English 5, Tamil 1), names masked, leakage-checked, grouped dev/validation/test, manifest, provisional labels | Built; labels provisional |
| Evaluation | Evaluator: web format, Twin through stored vectors, per-split and per-mode metrics, dev → validation/test calibration | Tested |
| Examples | Recall demo examples replaced with checked ones, plus one labelled missing-place example | Live-checked |
| Docs | organizer_questions (5 prioritised + switches), model_calls, architecture, data_sources, offline_mode, limitations, evaluation README, frontend README | Done |
| Coverage | Systematic Wikidata expansion (state × category × sitelinks) | **Running**: public SPARQL times out on some groups, which are retried one class at a time |

## 4. Earlier issues: current state
| Issue | State now |
|---|---|
| B1 no independent evaluation | **Partly addressed.** The web-sourced set exists, but it is assistant-paraphrased, not first-hand. No volunteers |
| B2 no-match not calibrated | **Still open.** Too few correct top-1 dev queries. Cautious wording is used |
| B3 OSM unfinished | **Partly addressed.** Partial OSM is in use (325/461 cells) and refreshes without re-embedding |
| B4 no ablation | **Done** (A/B/C/D/K on two dev splits). Real refinement sessions: none |
| B5 limited key | Open. About 552k tokens used. The user will swap the key in `.env` |
| B6 organizer questions | Written and prioritised. **Not yet sent; a team action** |
| B7 mobile/keyboard/GPS | **Browser-checked (16 Dec 22:20 IST)** at 375/390/768 px (in same-origin iframes; the browser window could not be resized) and desktop: no horizontal overflow; detection prompt → Yes applies a 50 km origin; Search this map area adds a removable chip; dialog focus in, Tab wrap, Escape closes, focus restored; all four GPS messages (geolocation stubbed, so no real permission prompt); feedback stores mode/place/verdict only; Recall answer + undo; Twin picker disables browse-only; no text below 4.5:1 contrast; Hindi UI. **Not checked:** a real phone, touch gestures, screen-reader speech |
| B8 nothing submitted | Open (feature freeze 15:00 IST 17 Dec) |
| C1 pre-start code | Disclosed in full, including the 16:57 smoke test |
| R1 hub records | **Reduced** by D1 and the Kind default. Some exact-coordinate generic records remain |
| R2 activities out-compete places | The Kind filter default handles this for normal use |
| R3 optimistic numbers | Dev and test are reported separately. The headline is test |
| R4 location words unused | Detected and offered as a confirm prompt |
| R5 coverage gaps | Measured (21/40 web Recall targets absent). Systematic expansion running |
| F1 sparse facts | Still sparse. Refinement mostly displays evidence |
| F2 weak demo examples | Replaced with checked examples |
| F3 pool fixed at 50 | 200 (dev-chosen) |
| D1–D3 approximate / dropped / basic records | Approximate records shown with an uncertainty circle; 164 moved to browse-only by D1; browse-only clearly marked |
| D8 raw dump in an early commit | Unchanged (history not rewritten); CC BY-SA text, attribution in `docs/licenses.md` |
| U1 map scroll zoom | Fixed (deliberate wheel) |
| U2 tiles/images IP | Disclosed in the privacy notice |
| U3 raw similarity | Moved into "Ranking details" |
| U5 Vite README | Replaced |
| O1/O2 in-memory sessions, no deployment | Unchanged; local demo only. No paid infrastructure provisioned |
| O3 PER_STATE | Default now 40 |
| O7 feedback untested in browser | Checked: one row written by the walkthrough (feedback id 1, recall, Jaisalmer Fort), no query text |
| Doc1–Doc5 | README and docs rewritten in this phase |

## 5. Measured results (index v20261216T164408Z, 1,260 searchable)
Web-sourced **test** (n=11 in-corpus): Hit@1 0.273, Hit@5 0.364, MRR 0.317. Validation n=3: Hit@5 0. Dev n=10: Hit@5 0.30 (decisions made here).
By mode, all splits: Recall Hit@5 0.143 (n=14) · Discover Hit@5 0.333 (n=6) · Twin Hit@1 0.50 / Hit@5 0.75 (n=4).
Seed **test** (team-written, n=17): Hit@5 0.294, MRR 0.184. The keyword baseline scores 0 on the web set (cross-script).
Param 2 query latency: median 552 ms, p95 1,669 ms (n=53, 16 Dec evening).
Details: `evaluation/README.md`. Raw reports: `evaluation/results/`.

## 6. Still to do before submission
1. Coverage expansion → rebuild → re-embed only new texts (`--dry-run` estimate first) → re-run evaluation.
2. Real-phone check if possible (touch, pinch zoom).
3. Final README and submission package; send the organizer questions (team action).
4. Optional only after that: local saves, compare view, EXIF, Place DNA (Place DNA needs Q5 answered first).
