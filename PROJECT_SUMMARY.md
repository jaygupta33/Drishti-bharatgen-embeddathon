# Drishti (formerly Pata): project summary (done and to do)

*Updated 17 Dec 2026, ~13:45 IST. Deadline: 17 Dec 2026, **18:00 IST**, when API access also ends. Feature freeze is
planned for **15:00 IST**.*

**Drishti (renamed from Pata on 17 Dec) is a multilingual geographical discovery platform with a focused Mumbai pilot and existing coverage across eight
Indian states.** It is a BharatGen Embeddathon 2026 entry. It helps people find public places by **describing** them,
in English, Hindi, Marathi, Tamil or Hinglish. **BharatGen Param 2 Embedding is the only AI model.** Everything else is
ordinary code (filters, geometry, cosine similarity, deterministic rules) and openly licensed data.

Detailed documents:
- [`README.md`](README.md)
- [`docs/PROJECT_STATUS.md`](docs/PROJECT_STATUS.md)
- [`docs/param2_capability_evaluation.md`](docs/param2_capability_evaluation.md)
- [`evaluation/README.md`](evaluation/README.md)
- [`docs/DRISHTI_COMPLETE_GUIDE.md`](docs/DRISHTI_COMPLETE_GUIDE.md) (everything in one place)
- [`docs/model_calls.md`](docs/model_calls.md)
- [`docs/organizer_questions.md`](docs/organizer_questions.md)

---

## 1. What has been done

### 1.1 Product (working, served locally at http://127.0.0.1:8765)
| Feature | What it does | State |
|---|---|---|
| **Mumbai pilot scope** (new) | Default scope. A visible switch selects **Mumbai pilot** or **All covered regions**. The Greater Mumbai municipal boundary (OSM, with a 1.25 km shore tolerance that never reaches Thane, Navi Mumbai or Mira-Bhayandar) is an eligibility filter applied before cosine; the query text is never changed. Neighbourhood filter by Wikivoyage district; map centred on Mumbai; real Mumbai coverage counts. Elephanta, Lonavala, Pune and Alibaug are outside the scope | Live, tested |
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
- **Live index:** `v20261217T080943Z`, activated 13:42 IST. It has **2,179 searchable places**.
  - Previous indexes: 2,129 places at 12:10 IST, and 1,246 before that.
- **Database:** 3,076 places, of which 2,179 are searchable and 897 are browse-only.
- **Searchable by state:** Maharashtra 449, Kerala 351, Karnataka 348, Tamil Nadu 306, Rajasthan 259, Uttarakhand 226,
  Himachal Pradesh 159, Goa 81.
- **Mumbai pilot data:** 220 places inside Greater Mumbai, 185 of them searchable. Sources added:
  - The Wikivoyage districts South Central and North Central.
  - 22 places from Wikipedia's "List of tourist attractions in Mumbai" and "Heritage structures in Mumbai", kept by a
    Wikidata type filter (for example Banganga Tank, Crawford Market, Chor Bazaar, the Victorian Gothic and Art Deco
    Ensembles, J. N. Petit Library).
  - Full-article descriptions for 461 places nationwide whose articles had been missing at the previous build.
  - Audit: `evaluation/mumbai/audit_live.json`.
- **Coverage expansion:**
  - The systematic Wikidata search (state × category) now saves results as they arrive and falls back to one query per
    district when a query times out.
  - 242 more places were added overnight, mainly Karnataka (40 → 150) and Goa (0 → 39). No earlier place was dropped.
- **Text in other languages:** Hindi, Marathi and Tamil Wikipedia intros were downloaded (2,350). Tested, they gave no
  gain, so they are not used for search.

### 1.3 Param 2 capability work (all measured on the competition endpoint)
| Experiment | Result | Decision |
|---|---|---|
| **Query instruction** (documented `"Retrieve text based on user query."`) | Dev MRR 0.352 → 0.489. **Held-out Hit@5 0.200 → 0.433, MRR 0.148 → 0.276**. Generic "hub" records appear less often | **Adopted in production** (fixed on dev before held-out) |
| **Context length** | Limit is 2,048 tokens. Longer input returns HTTP 200 but is **silently truncated** | Recall refuses inputs that reach the limit |
| **Needle in a haystack** (synthetic, 5 languages) | One detail is found well above chance at every length, but its weight fades as text grows. Tamil and Hinglish queries are weakest | Informs description length and memory guidance |
| **Description length** (60-place pilot) | ~1,024-token source-backed descriptions: dev MRR 0.488 → 0.553; **held-out 0.210 → 0.335** (17 queries better, 6 worse; Hindi 0.19 → 0.46). 128 tokens is worse; 1,800 adds nothing | **Full index built and activated** (§1.4) |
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
- **Live index `v20261217T063519Z`** (2,129 places, ~1,024-token descriptions; activated because end-to-end results
  improved):

  | Metric | Before | Now |
  |---|---|---|
  | Seed test MRR | 0.342 | 0.533 |
  | Seed test Hit@1 | 0.118 | 0.412 |
  | Seed dev MRR | 0.692 | 0.790 |
  | Web coverage | 0.397 | 0.559 |
  | Web end-to-end Hit@5 | 0.147 | 0.162 |
  | Web end-to-end Hit@20 | 0.191 | 0.221 |

  - Web queries: 13 got better and 5 got worse.
  - Regressions: web test-split MRR 0.132 → 0.119; two Marathi Discover queries now lose to generic town records.
  - Record: `evaluation/index_decision_v20261217T063519Z.json`.

- **Param 2 vs non-model search** (same places, queries and filters; `evaluation/baseline_comparison.json`):

  | Method | Hit@5 | MRR |
  |---|---|---|
  | Param 2 | 0.484 | 0.366 |
  | BM25 | 0.210 | 0.167 |
  | TF-IDF | 0.210 | 0.160 |
  | Fuzzy trigram | 0.177 | 0.103 |
  | Regex name matching | 0.000 | 0.003 |
  | Random | 0.007 | 0.006 |

  - Param 2 beats BM25 in 36 queries vs 7 (p = 9×10⁻⁶).
  - It dominates in Hindi, Marathi and Tamil.
  - BM25 is slightly better on English queries (n=11).

### 1.5 Compliance and security
- One model adapter: `backend/app/services/param2.py`. It sends only the documented request fields, and every call is
  logged with its purpose and token count; raw queries are never logged.
- Ranking is unchanged: confirmed filters → Param 2 → direct cosine → stable ID tie-break. No re-ranker, fusion or
  second model.
- The API key exists only in the server `.env`, never in git or the frontend; a test checks both.
- GPS is never sent to the model.
- **Disclosed:** code was written before the official start, and a two-request API smoke test ran at 16:57 IST. Git
  history is unmodified. Organizer clarification has been requested but **not received**.
- **Token use:** about 1.93M tokens in total (index builds 1.58M, capability experiments about 340k).

### 1.6 Engineering
- Backend: FastAPI, SQLite, NumPy. Frontend: React 19, Vite, TypeScript, Leaflet.
- **27 automated tests pass.**
- 26 commits, with history preserved.
- Index versions can be rolled back: the older index stays on disk and `CURRENT` decides which one is live.

---

## 2. Current status and what is still to do

### 2.1 Live right now (13:45 IST)
- **Demo:** http://127.0.0.1:8765, healthy. It opens on Mumbai pilot scope.
- **Live index:** `v20261217T080943Z`, 2,179 searchable places, activated 13:42 IST. Decision record:
  `evaluation/index_decision_v20261217T080943Z.json`.
- **Mumbai evaluation** (32 constructed diagnostic queries, not independent; Mumbai scope, end-to-end):
  - Hit@1 0.625, Hit@5 0.875, Hit@10 0.938, MRR 0.748.
  - With the previous index: MRR 0.701.
  - With the previous index and all regions: MRR 0.354, so the geo filter is the main effect.
- **Nationwide:**
  - Web set unchanged.
  - Seed set Hit@5 unchanged; Hit@1 0.500 → 0.433 (two queries now rank 2; disclosed).
- **Rollback:** write `v20261217T063519Z` to `data/index/CURRENT` and restore
  `data/baseline/pata_before_mumbai_20261217.sqlite`. Older indexes are kept.
- **Tests:** all 29 pass. New tests cover the boundary and Recall keeping its scope.
- **Fixed today:** Recall refinement sessions had been dropping the geographical scope and so searched all regions. The
  showcase examples caught this.
- **Operational incident (resolved):**
  - Copying the candidate DB file over the live file while the server ran in SQLite WAL mode corrupted the live copy
    briefly (about 1 minute at 13:41).
  - The candidate and the backup both passed `integrity_check`. The live DB was reinstalled with the SQLite backup API
    and the server restarted.
  - The corrupt copy is quarantined in `data/baseline/corrupt_1341/`.

### 2.1a Rename and interface refresh (14:20–14:45 IST, before the freeze)
- The product is now **Drishti** (दृष्टि, "vision") in the UI, page title, About page, API title and docs. Git history,
  the folder and internal `PATA_*` names are unchanged.
- **Light/dark theme toggle.** It follows the system preference until the user chooses, is applied before first paint
  (no flash) and darkens only the map tiles.
- **Visual refresh.** Glass header, gradient brand and new logo (a map pin with an eye), hero search panel with a gradient
  border, pill navigation, animated cards with hover lift, and a slide-in details drawer. Motion is reduced when the
  system asks for it.
- **No change** to search, filters, ranking or data. Checked in the browser in both themes (Discover and Recall); all
  29 tests pass.
- **14:45 IST, at the user's request:**
  - Removed the About & coverage page. Data credits stay in the footer and on every result.
  - Restyled to the flat "paper" look from the team's redesign patches. Nunito is bundled with the app. The search box
    is an index card, buttons are yellow and the header tabs are underlined.
- **About 15:00 IST:**
  - The dark-mode index card is now dark paper; it was bright white.
  - New start screen: "Explore Greater Mumbai" shows 170 searchable places as photo cards with category chips and map
    markers. It makes no model call, is not ranked by AI (photos first, then A to Z) and says so on screen. A test
    checks this.

#### 2.1b Area kind and short-query hint (17 Dec, ~15:20 IST, user-approved after the freeze)
- **Problem reported:** "koi dhyan karne ki jagha" (Mumbai scope) ranked Dharavi and Mazagaon Court first. The top 8 scores
  were within 0.018; Global Vipassana Pagoda was 6th. Rewording ("dhyan karne ki shaant jagah", Devanagari, or English)
  puts the pagoda or Chaitya Bhoomi first.
- **Hub check (462 cached query vectors, Mumbai scope):** Juhu, Breach Candy, Gorai Beach, Khar Danda appear in about half
  of all top-10 lists (uniform expectation 27).
- **Change 1, "area" kind:** the 13 records whose Wikidata P31 is "neighborhood" or "suburb" (Juhu, Bandra, Colaba, Worli,
  Breach Candy, Matunga, Pali Hill, Versova, Malabar Hill, Mazagaon, Altamount Road, East Fort, Kala Ghoda Statue) are kind
  `area`: still searchable, outside the default kinds. No vectors changed, no ranking change. Measured on a copy first:
  Mumbai benchmark, seed and web-sourced sets **exactly unchanged**. Rule in `scripts/build_places.py` (`AREA_CLASSES`);
  DB backup `data/baseline/pata_before_area_kind_20261217.sqlite`.
- **Change 2, hint:** fewer than 5 words, or top-5 scores within 0.02 → "add a detail or two" note. Display only.
- **Does not fix that exact query** (Dharavi and Mazagaon Court have no Wikidata ID); spelling correction or query
  rewriting would need another model, which the rules forbid.

### 2.1c Tamil-script report and the city-name hint (17 Dec, ~15:40 IST)
- **Report:** "ஏக் ஈஸி ஜகா ஜஹான் பே ஹம் தியான் கர் சாகே அவுர் மும்பை மை ஹோ" gave wrong results. That text is **Hindi written in
  Tamil letters**, not Tamil; Param 2 can't read it (results: gymkhanas, art gallery). Real Tamil works.
- **Second cause, all languages:** naming Mumbai in a Mumbai-scoped query pulls results to city pages. Measured:
  "a quiet place to meditate in Mumbai" → North Mumbai, Tower of Silence; without it → Global Vipassana Pagoda, Chaitya
  Bhoomi, Kanheri Caves. Same in Hindi ("मुंबई में …") and Tamil ("…, மும்பையில்" → North Mumbai; without → Pagoda).
- **Fix (display only, ranking untouched):** in Mumbai scope, when location detection finds Mumbai, show a hint with a
  "Remove it and search again" button that visibly removes the city word (and a linking word) from the box and searches.
  The redundant "Search near Mumbai?" chip is hidden in that case. `frontend/src/components/CityNameHint.tsx`.

### 2.1d All 22 scheduled languages (17 Dec, ~16:00–16:30 IST)
- **Search:** 10 Mumbai queries in English and all 22 languages (230 Param 2 calls, purpose `experiment_languages22`).
  22-language average Param 2 Hit@1 0.51 / Hit@3 0.78 / MRR 0.66 vs keyword 0.09 / MRR 0.14. Queries team-written with AI
  help, not speaker-checked. `evaluation/languages22/README.md`.
- **Names:** fetched Wikidata names for Bodo, Dogri, Kashmiri, Konkani, Maithili, Manipuri, Santali, Sindhi (621 added; lookup
  and detection only, index unchanged). 20 of 22 languages now have names; Bodo and Dogri have none on Wikidata. DB backup
  `data/baseline/pata_before_more_names_20261217.sqlite`.
- **Interface:** "+16" language picker; core strings and Recall questions in 16 more languages (`frontend/src/i18n_more.ts`,
  `backend/app/services/questions_more.py`), rest falls back to English. Bodo, Kashmiri, Manipuri, Santali not offered.
  **Needs native-speaker review.**

## 2.2 Nationwide list expansion: stopped
The 1,650-place nationwide Wikipedia-list candidate was not activated and is no longer pursued, as the Mumbai brief
asked. Only Greater Mumbai places from the lists were kept.

### 2.3 Before submission (by the 15:00 IST freeze)
- A browser walkthrough of the Mumbai scope switch, the neighbourhood filter, Discover, Recall (short and long) and Twin.
- **Team actions:**
  - Send `docs/organizer_questions.md` to the organizers.
  - Put the final competition key in `.env` if a new one is issued.
- No new features after 15:00. No index activation after 14:30.

### 2.4 Issues we are facing now
| Issue | Impact | What we are doing |
|---|---|---|
| **The machine slept overnight**, twice (~05:00–06:20 and ~09:00–11:50 IST) | Downloads stopped for hours, so the long-description build was ~3.5 hours late and 464 places got short text | Keep the machine awake and online until submission |
| **Wikipedia rate limits** | Full article text comes one page per request, ~6 s each; parallel jobs slow each other | Jobs run in sequence; places without articles keep short text |
| **Wikidata query timeouts** (SPARQL) | Some state/category searches fail | Per-district fallback, and now Wikipedia list pages, which need no SPARQL |
| **Most missing evaluation places are villages, towns or hills** (Kuldhara, Longewala, Diveagar, Kundadri, Venur, ...), which the category-based expansion skipped; ~8 are on no open source at all (Jivdani Mata temple, Khadshi waterfall, ...) | Coverage stays the main limit on Recall | Wikipedia lists add many monuments and temples, but not villages. Truly local places have no open, licensed source. Review sites (Google Maps, TripAdvisor) don't permit reuse |
| **New places with short or thin text** (dams, minor peaks) can crowd out better matches | Earlier, adding short-text places raised coverage but lowered accuracy among found places | Every new index is evaluated against the live one before activation |
| **Two regressions in the live index**: two Marathi Discover queries now lose to generic town pages; web test-split MRR 0.132 → 0.119 | Discover is slightly worse for some generic "near a town" queries | Documented; not fixable without re-ranking, which the rules forbid |
| **Long, rambling memories** dilute the embedding (MRR 0.36 → 0.04–0.12 in a synthetic test) | Recall works best with short, distinctive details | UI tip; LLM clue extraction and fusion are not allowed |
| **API key usage limits** | About 2.30M tokens used so far (370k for the Mumbai build); running out would stop live searches | Each build re-embeds only changed text; dry-run cost check before every build |
| **Organizer answers not received** (pre-start work, Twin's stored vectors, keeping vectors after the API window) | Compliance is disclosed but not confirmed | `docs/organizer_questions.md` must be sent by the team |
| **Time:** freeze at 15:00 IST, deadline at 18:00 IST | Little room for new work | Mumbai candidate activated at 13:42; no further index changes |
| **Mumbai coverage is partial** | 185 searchable places; many local temples, markets and neighbourhood spots have no open, licensed source | Disclosed in the UI ("Not every place in Mumbai is covered") and docs |
| **Seed regression from the Mumbai index** | Two queries dropped from rank 1 to 2 because of new Mumbai near-duplicates (Ferry Wharf next to the Gateway of India; Raudat Tahera vs Bibi ka Maqbara) | Accepted and disclosed; no re-ranking allowed |

### 2.5 Known open limitations (documented, not fixable before the deadline)
- **No independent user evaluation.** All web queries are paraphrases written with model help.
- **Hinglish is effectively unmeasured:** no natural Hinglish travel text was found on readable public sites.
- **No-match calibration is unreliable** (too little dev data), so results stay "possible candidates".
- **Coverage gaps remain.** About half of the remembered places in the web set are not in the dataset.
- **Long, rambling memories retrieve poorly.** Only user guidance is possible without other models.
- **Partial OSM data:** 325 of 461 map cells, because the public servers were overloaded.
- **Local demo only.** No deployment, and sessions are held in memory.
- **History not rewritten:** the endpoint hostname (not a credential) remains in two early commits.

---

## 3. Ambition: what Pata becomes with complete data

**Today's limit is data, not the model.** What we measured:
- Of the remembered places Pata fails to find, most fail because the place is **not in the dataset**: 27 of 38 failed
  web Recall queries were missing or browse-only (§1.4).
- When the place *is* there, Param 2 finds it across languages and scripts. Hindi, Marathi and Tamil descriptions
  retrieve English place texts with MRR 0.27–0.34, where keyword search scores 0.01–0.07 (§1.4).
- Coverage of answerable web targets is 0.559. End-to-end Hit@5 is 0.162, against 0.289 for targets that are in the
  index.

**Languages measured so far:** queries in English, Hindi, Marathi, Tamil and Hinglish (romanised Hindi), in three
scripts. The interface is in English, Hindi and Marathi. Other Indian languages have not been measured by us. The Param 2
model card reports Indic benchmark results (MTEB Indic 79.97 at 2048 dims), but we have not verified per-language
behaviour beyond these five.

**Data that exists but that we could not use** (paid, proprietary or not openly licensed):
- Google Maps and TripAdvisor place pages and reviews: user descriptions in many Indian languages, ideal for Pata, but
  their terms forbid reuse.
- State tourism department and Incredible India content; travel blogs and travelogues; regional newspapers and
  magazines. All copyrighted without open licences.
- Temple trusts, local guides and community knowledge, which are rarely digitised.

Usable later with more time: Government Open Data (data.gov.in, GODL-India licence) such as village directories and
monument lists; full OpenStreetMap for all of India; and Wikipedia in every Indian language, not just
English-first selection.

**Pata with complete, licensed data, using the same single embedding model:**

| Today | With complete data |
|---|---|
| 8 states, 2,129 searchable places | All 36 states and union territories, down to village-level shrines, waterfalls, ghats, tanks, step-wells and viewpoints |
| Place text mostly English | Each place described by many people in many languages. Param 2 puts them all in **one shared space**, so a Tamil memory can match a place described only in Kannada or English, as our cross-script results already show for Hindi, Marathi and Tamil |
| Recall fails mostly because the place is missing | Recall becomes limited by memory quality, not coverage. If coverage were complete and accuracy on found places stayed at today's level, end-to-end Hit@5 would rise from 0.162 towards ~0.29. *This is an inference from current measurements, not a measured result*; richer descriptions (the long-description gain) would likely push it further |
| One description per place | Several descriptions per place (history, appearance, access, festivals) from different sources. Embedding them separately is a question for the organizers (organizer question Q5) |
| Short user memories work best | People can paste a long family story; distinctive details match richer place texts |

**Who it helps:**
- People trying to find a childhood or family place they can't name, including elderly people and the diaspora.
- Travellers searching in their own language rather than English.
- Small, little-known local places, which become discoverable, helping local tourism.
- A multilingual record of heritage and memory.

**Scale is practical with one embedding model:**
- A 2048-d float32 vector is 8 KB, so **1 million places take about 8.2 GB**, or about 4.1 GB at 1024 dims. In our
  dimension test, 1024 dims cost little accuracy (dev MRR 0.489 → 0.478).
- Exact cosine search over 1M vectors is fine on one server. Approximate nearest-neighbour search would be faster, but
  it changes the ranking, so it would need organizer approval under the current rules.

**What would still be out of scope under the hackathon rules:** voice input (needs a speech model), photo search (needs
a vision model), and summarising memories with an LLM. Pata deliberately uses only Param 2 Embedding.
