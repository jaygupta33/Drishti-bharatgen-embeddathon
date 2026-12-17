# Drishti (दृष्टि): the complete guide

*Written 17 Dec 2026, ~15:05 IST, from the code, database and evaluation files in this repository. Every number is a
measured value with its source given. "Drishti" means vision or sight. The project was called **Pata** until 17 Dec;
the repository folder, git history and internal names (`PATA_*` settings, `data/pata.sqlite`) still use the old name.*

---

## Contents
1. [What Drishti is, in one minute](#1-what-drishti-is-in-one-minute)
2. [Who it is for: use cases](#2-who-it-is-for-use-cases)
3. [Every feature, in detail](#3-every-feature-in-detail)
4. [The embedding model: where, how and when it is used](#4-the-embedding-model-where-how-and-when-it-is-used)
5. [How a search works, step by step](#5-how-a-search-works-step-by-step)
6. [The data](#6-the-data)
7. [The Mumbai pilot](#7-the-mumbai-pilot)
8. [How well it works: evaluation](#8-how-well-it-works-evaluation)
9. [Strengths](#9-strengths)
10. [Shortcomings and limitations](#10-shortcomings-and-limitations)
11. [Privacy, security and compliance](#11-privacy-security-and-compliance)
12. [Architecture and engineering details](#12-architecture-and-engineering-details)
13. [API reference](#13-api-reference)
14. [What we could integrate with](#14-what-we-could-integrate-with)
15. [Future ideas](#15-future-ideas)
16. [Glossary](#16-glossary)

---

## 1. What Drishti is, in one minute

Drishti is a **multilingual geographical discovery platform with a focused Mumbai pilot and existing coverage across
eight Indian states**. You describe a place in your own words and language, and Drishti shows the public places whose
descriptions mean the most similar thing. It works for places you *want to experience* and for places you *remember
but can't name*.

- **Languages tested:** English, Hindi, Marathi, Tamil and Hinglish (Hindi in Latin letters). The interface is in
  English, Hindi and Marathi.
- **Coverage:** 3,076 public places in Maharashtra, Kerala, Karnataka, Tamil Nadu, Rajasthan, Uttarakhand, Himachal
  Pradesh and Goa.
  - **2,179** are searchable (they have a Param 2 embedding).
  - **Greater Mumbai** has **220** places, 185 of them searchable.
- **One AI model only:** BharatGen **Param 2 Embedding**. Everything else is ordinary code (filters, geometry,
  arithmetic) and openly licensed data. There are no chatbots, translation, image recognition, speech or re-ranking
  models.
- **Ranking rule (never changed):** user-confirmed filters → Param 2 embeddings → direct cosine similarity → stable
  ID tie-break.

**Example.** You type *"समुद्रात एक दर्गा होता, तिथे जायला अरुंद रस्ता होता आणि भरतीच्या वेळी तो पाण्याखाली जातो"*
(Marathi for "There was a dargah in the sea, reached by a narrow path that goes under water at high tide"). Drishti
returns **Haji Ali Dargah** first. It does this without translating the sentence and without the name appearing in
the query.

---

## 2. Who it is for: use cases

| Who | What they want | How Drishti helps | Mode |
|---|---|---|---|
| A family planning a weekend | "A quiet beach with a fort nearby where we can watch the sunset" | Describes an *experience*, not a name; filters by distance from home | Discover |
| Someone with a childhood memory | "A Buddhist cave on a hill in a forest, with monks' rooms, reached by a local train" | Finds a place from fragments; follow-up yes/no questions narrow it down | Recall |
| A traveller who loved one place | "Places like Juhu Beach, but in Mumbai" | Finds places whose descriptions are close to a known place | Place Twin |
| A non-English speaker | Types in Hindi, Marathi or Tamil | Searches English-language sources directly; Param 2 is multilingual | All |
| A Mumbai visitor without a plan | Opens the site | Browses Mumbai places on a map with photos, by category | Start screen |
| A heritage or culture student | "Gothic stone buildings with a clock tower" | Finds the Victorian Gothic ensemble and Rajabai Clock Tower | Discover |
| A teacher planning a school trip | "A museum with ancient sculptures in a garden" | Ranked candidates with source text, photos and licences | Discover |
| Someone checking a forwarded photo or story | "A mosque on an island reached at low tide" | Candidate names with evidence to verify | Recall |

**Not for:** booking, prices, opening hours, crowd levels, private homes or people, or navigation. Drishti has no data
on those and says so.

---

## 3. Every feature, in detail

### 3.1 Start screen: "Explore Greater Mumbai"
Before any search, Discover shows the places in the current scope.
- **Photo cards** with name, category, neighbourhood and photo credit (photographer and licence).
- **A map** with every place as a marker. Clicking a card or marker opens the place details. Hovering a card
  highlights its marker.
- **Category chips** with counts: Everything, attraction, temple, church, park or garden, fort, museum, beach,
  monument, hill or peak, market. These are the top 10 categories in the scope; "destination" and "activity" are left
  out.
- **Order:** places with a photo first, then A to Z. **This is not an AI ranking**, and the screen says so.
  - It makes no model call (`GET /api/browse`), and a test checks that.
- With **All covered regions** selected, the same screen shows 2,126 places across India.
- Typing a description and searching replaces this view with ranked results.

### 3.2 Discover: find places to experience
- **Input:** a free-text description (up to 1,000 characters) in any language.
- **Example chips** change with the scope:
  - **Mumbai:** a Hindi seaside walk, an English sea-wall promenade, Marathi Gothic buildings. Each was checked with
    real Param 2 calls.
  - **All regions:** nationwide examples.
- **Filters you confirm** (nothing is inferred silently):
  - **From:** anywhere, my location (GPS, optional) or a known place (typed and picked from a list).
  - **Radius** in km (straight-line), when an origin is set.
  - **Type of place:** 28 categories (temple, fort, beach, waterfall, museum, ...).
  - **Kind of result:**
    - Places and towns (the default).
    - Everything.
    - Towns and destinations only.
    - Specific places only.
    - Activities only.
    - Neighbourhoods and areas (Wikidata "neighborhood"/"suburb" records such as Juhu, Bandra, Colaba; 13 records,
      outside the default since 17 Dec because they crowded many unrelated result lists).
  - **Area of Mumbai** (Mumbai scope) or **State** (all regions).
  - **Search this map area:** restricts the search to the visible map rectangle.
- **Detected place names.** If you write "near Lonavala" or "राजस्थान में", Drishti suggests "Search near X?". It
  applies only if you click, and a mention near words like "maybe", "शायद" or "कदाचित" is marked as uncertain.
- **Results:** a list and a map side by side (they switch on phones). Each result card shows:
  - The rank, the name, the category and the location.
  - A **source excerpt** in quotes, with its source (Wikivoyage or Wikipedia).
  - **Mapped nearby features** from OpenStreetMap (for example "Haji Ali Bay (222 m)").
  - A licensed **photo**, or a placeholder.
  - **Details & evidence**, **Directions ↗** (Google Maps; only for exact coordinates), **Find similar** and
    **Ranking details** (the cosine score).
- **Result banner:** always "Possible candidates. We cannot reliably identify the exact place from the available
  evidence." We could not calibrate a reliable "no match" threshold, so we never claim certainty.
- **Short-query hint:** when the description has fewer than 5 words, or the top 5 scores are within 0.02 of each other,
  a note asks for one or two more details (what it looked like, what you did, what was nearby). It never changes the
  results. Example: "koi dhyan karne ki jagha" gave near-tied scores with Dharavi first; "dhyan karne ki shaant jagah"
  puts Global Vipassana Pagoda first.
- **City-name hint (Mumbai scope):** if the description names Mumbai itself (in any script: "Mumbai", "Bombay",
  "मुंबई", "மும்பை"), a note explains that the scope switch already does that and naming the city pulls results toward
  general city pages. A **"Remove it and search again"** button deletes the city name (and a linking word like "in" or
  "में") from the box, visibly, and searches again. Measured: "a quiet place to meditate in Mumbai" → North Mumbai first;
  without "in Mumbai" → Global Vipassana Pagoda first. The same happens in Hindi and Tamil.
- **Ranking note** under the results: "Ranked by direct cosine similarity among N of 2,179 indexed places that pass
  your confirmed filters."

### 3.3 Recall: find a place you remember but can't name
- **Input:** a memory of up to **5,000 characters** (several paragraphs are fine) in any language.
- **Live length meter:** characters, an estimated token count against Param 2's 2,048-token limit, and after each
  search the exact tokens used.
  - Input that reaches the limit is **refused with a request to shorten it, never silently cut**.
  - Over 400 characters, a tip says: put distinctive details first.
- **Search scope:**
  - All indexed regions are searched by default, or only Mumbai in Mumbai scope.
  - An optional "Region you remember" becomes a *view* you can switch, not a hard filter.
- **Candidate pool:** the top 200 places by cosine. This size was chosen on development data: it kept the target 88–100%
  of the time.
- **"Narrow it down" questions:**
  - **Question list:** 10 yes/no questions (place of worship, fort or palace, lake, river, waterfall, sea or beach,
    hills, forest, cave, museum), in English, Hindi and Marathi.
  - **Answers:** Yes, No or Don't remember. An "I am certain" box hides contradicting places.
  - **Unknowns are never removed.** A place is hidden only when its *stored, sourced* fact contradicts a *certain*
    answer.
  - **Ranking is never changed by answers.** It stays in cosine order; answers only filter or annotate.
  - **Question choice is deterministic:** the question that best splits the current candidates is asked first. No model
    is involved.
  - Undo, reset and "None of these" are available.
- **Each card shows** matched, contradicted and unknown clues.
- **The memory is never stored.** Only the *vector* is kept in memory, for 30 minutes, so follow-up questions need no
  new model call.

### 3.4 Place Twin: places like one you know
- Type a known place (for example "Juhu Beach") and pick it from the list.
- Drishti compares that place's **stored** Param 2 vector with every other eligible place. **No new model call.**
- **Options:** same type only, distance from an origin, and the scope.
- **Note shown:** similarity compares *descriptions*. It doesn't prove similar cost, access, climate or crowds.
- **Example:** places like Juhu Beach in Mumbai scope return Girgaon Chowpatty, Marvé Beach and Manori Beach.

### 3.5 Place details panel
Opens from any card or marker and slides in from the right. It shows:
- A large licensed photo with author and licence.
- The source excerpt, with a link to the **exact revision** and its licence.
- A **fact table** with three states (yes / no / unknown), each with the method that produced it (for example
  `osm_forest_within_1500m`).
- Mapped nearby features (OSM), coordinates (approximate ones are marked) and OSM and directions links.
- Whether the place is in the semantic index, and the exact text that was embedded.

### 3.6 Mumbai pilot scope
- A **Search area** switch: **Mumbai pilot** (the default) or **All covered regions**. The choice is remembered.
- In Mumbai scope:
  - The map centres on Mumbai, the coverage line shows Mumbai counts, and the "Area of Mumbai" filter lists 7
    Wikivoyage districts.
  - The geographical filter applies to Discover, Recall (including follow-up questions) and Twin.
- Details: [§7](#7-the-mumbai-pilot).

### 3.7 Interface
- **Look:** a flat "paper" design from the team's redesign.
  - Nunito font, bundled with the app so no request goes to Google.
  - A light grey desk with white paper cards, yellow primary buttons and dark ink text.
  - A white sticky header whose tabs are bold and underlined when active.
- **The search box is an index card:** the heading sits above a red rule line, and you type on blue ruled lines.
- **Light/dark theme toggle (sun/moon button):**
  - It follows the system setting until you choose, and it is applied before the page appears (no flash).
  - In dark mode the index card becomes dark paper and the map tiles are darkened, while markers keep their colours.
- **Animations:** cards rise in one by one and lift on hover; the details drawer slides in. All motion is switched off
  when the system asks for reduced motion.
- **Languages:** EN / हिं / मरा for the whole interface, plus a "+16" picker with core strings in Tamil, Telugu, Kannada,
  Malayalam, Bengali, Gujarati, Punjabi, Odia, Assamese, Nepali, Urdu, Sindhi, Konkani, Maithili, Dogri and Sanskrit
  (untranslated strings fall back to English; Recall questions are in all 19). Text boxes switch direction automatically for
  Urdu and Sindhi.
- **Accessibility:**
  - Keyboard focus rings, ARIA labels, and radio-group semantics for the scope switch.
  - The map zooms on scroll only after you click it, so scrolling the page never zooms the map.
- **Mobile:** below 860 px a list/map toggle appears and the layout stacks.
- **Privacy notice:** shown before the first search. It must be acknowledged once per browser session.

### 3.8 Behaviour when things go wrong
| Situation | What the user sees | What still works |
|---|---|---|
| Param 2 key missing, expired or out of quota | "Param 2 unavailable …; no other model is used as a fallback" (HTTP 503) | Browsing, name lookup, filters, place details, Place Twin (stored vectors), the start screen |
| Index not loaded | A banner explains the problem | Name lookup and details |
| No place passes the filters | "No indexed place satisfies the current filters." | Changing filters |
| Too many searches | "Too many searches; please wait a minute." (30 per minute per IP) | Everything else |
| Memory too long | "Shorten your memory" with the token count | Editing the text |

### 3.9 Organizer switches
Each feature can be turned off without code changes: `PATA_FEATURE_TWIN`, `PATA_FEATURE_REFINEMENT` and
`PATA_FEATURE_LOCATION_DETECTION` (set to `0`).

---

## 4. The embedding model: where, how and when it is used

### 4.1 Which models
**Exactly one: BharatGen Param 2 Embedding** (`param2-embedding`).
- No other embedding model, language model, translator, transliterator, OCR, image model, speech model, classifier or
  re-ranker exists in the code.
- Every call goes through **one adapter**, `backend/app/services/param2.py` → `Param2Client`.
- Check: `grep -rnE "openai|anthropic|gemini|transformers|sentence_transformers|/embeddings" backend scripts frontend/src`.
  The only `/embeddings` hit is the adapter.

### 4.2 The API contract (verified on the endpoint)
- **Request:** `POST {PARAM2_API_BASE_URL}/embeddings` with `Authorization: Bearer <key>` and body
  `{"model": "param2-embedding", "input": [texts], "instruction"?: str, "dimensions"?: int}`.
  The adapter refuses any other field.
- **Output:**
  - **2,048 numbers per text, L2-normalised** (length 1). Drishti re-normalises anyway and rejects any other size.
  - `usage.prompt_tokens` and `usage.cost` (0.0001 per token) are reported per request.
- **Input limit: 2,048 tokens.** Longer input returns HTTP 200 but is **silently truncated**, which we measured.
  Drishti therefore refuses Recall input that reaches the limit.
- **Batching:** 16 texts per request (`PARAM2_BATCH_SIZE`). The timeout is 60 s.
- **Retries:** HTTP 429 or 5xx are retried a bounded number of times, honouring `Retry-After`, then reported as
  unavailable. 401/403 → "key rejected (expired or invalid)".
- **Characters per token** (measured): English 3.36, Hindi 3.43, Marathi 3.53, Tamil 3.54, Hinglish 2.52.

### 4.3 Documents versus queries
| | Documents (places) | Queries (what users type) |
|---|---|---|
| Instruction | **none** (as the model card specifies) | **"Retrieve text based on user query."** (adds 7 tokens) |
| When embedded | offline, when the index is built | live, at search time |
| Stored? | yes: `data/index/<version>/vectors.npy` and a content-hash cache | **never stored**; Recall keeps the vector in memory for 30 min |
| Text | a source-backed description of about 1,024 tokens (§4.5) | the user's words, **unchanged** (no translation or rewriting) |

### 4.4 Every place in the code that calls the model
| # | Purpose (as logged) | Where | When | Input | Output used for |
|---|---|---|---|---|---|
| 1 | `index_documents` | `scripts/build_index.py` → `embed_documents` | Offline, only for places whose description text changed (content-hash cache) | Place description, ~1,024 tokens max | The semantic index (one 2,048-d vector per place) |
| 2 | `query_discover` | `backend/app/main.py` → `discover()` → `embed_query` | Each Discover search | The user's text plus the instruction | Cosine against eligible places |
| 3 | `query_recall` | `backend/app/main.py` → `recall()` → `embed_query_checked` | Each **new** Recall search (follow-up answers reuse the vector) | The memory (≤ 5,000 chars) plus the instruction; refused at 2,048 tokens | Cosine; the candidate pool |
| 4 | `evaluation_query`, `evaluation_query_mumbai` | `scripts/evaluate.py`, `scripts/experiments/mumbai_eval.py` | Evaluation runs only (vectors cached) | Labelled test queries | Accuracy metrics |
| 5 | `evaluation_ablation_documents` | `scripts/evaluate.py --ablation`, `scripts/text_experiments.py` | Experiments only | Alternative description variants | Choosing description format |
| 6 | `experiment_*` | `scripts/experiments/*.py` | Capability experiments only | Test queries, real place texts, labelled synthetic sentences | `docs/param2_capability_evaluation.md` |

**No model call happens for:**
- Search features: Place Twin, compare, Recall follow-up questions and question choice, place-name detection, filters,
  the Mumbai boundary, map-area search, distances.
- Display: maps, photos, evidence, name lookup, the start screen.
- Other: feedback.

**GPS coordinates never reach the model.**

### 4.5 What text a place is embedded from
The description is assembled by `ordered_material()` and cut at about 1,024 tokens (`scripts/apply_long_descriptions.py`).
The parts come in a fixed order:
1. **Header:** name, category and location, for example "Haji Ali Dargah. Dargah in Mumbai, Maharashtra."
2. **Wikivoyage** listing text (travel-guide description), when it exists.
3. **Wikipedia article:**
   - The lead section, then sections whose headings mention architecture, description, structure, layout, features,
     design, interior, exterior or geography.
   - Then history sections, then the rest.
   - Skipped: "See also", references, notes, external links, bibliography and gallery.
4. **"Also known as:"** up to 12 Wikidata names and aliases (other languages and scripts).

Prices, opening hours, phone numbers and URLs are excluded. Places with too little text (under 160 characters of
source) are **browse-only**: visible, but not in the semantic index.

### 4.6 How the scores are used
- Every vector has length 1, so **cosine similarity = dot product**: one matrix–vector multiplication over all 2,179
  places, which takes about 1 ms.
- **Ranking:** sort by score; ties are broken by place ID (deterministic).
- There is **no fusion with keyword scores, no re-ranking and no hubness correction**, all of which the competition
  rules forbid without approval. BM25 and keyword methods exist **only as evaluation baselines**.

### 4.7 What we learned about Param 2 (all measured; details in `docs/param2_capability_evaluation.md`)
| Experiment | Finding | What we did |
|---|---|---|
| Query instruction | Held-out Hit@5 **0.200 → 0.433**, MRR **0.148 → 0.276**; generic "hub" records appear less | Adopted for all queries (decided on dev data first) |
| Context length | Limit 2,048 tokens; longer input silently truncated | Recall refuses rather than truncates; token meter in the UI |
| Needle in a haystack (5 languages) | One detail is found well above chance at every length, but its weight fades as the text grows; Tamil and Hinglish are weakest | Description length cap; "put distinctive details first" tip |
| Description length (60-place pilot) | About 1,024-token descriptions: held-out MRR **0.210 → 0.335**; 128 tokens worse; 1,800 adds nothing | Used for the whole index |
| Dimensions (2048/1024/512/256) | Every smaller size loses accuracy, Marathi most; the endpoint's `dimensions=1024` equals keeping the first 1,024 numbers | Keep 2,048 |
| Long rambling memories (synthetic) | Wrapping a real memory in ~300 tokens of unrelated narrative drops MRR **0.36 → 0.04–0.12** | Honest UI guidance; LLM clue extraction is not allowed |
| Other-language Wikipedia intros | Adding Hindi, Marathi and Tamil intros to place text gave no gain | Not used for search (kept as aliases and evidence) |

### 4.8 Model usage and cost
From the `model_calls` table on 17 Dec 2026 (~13:45 IST): about **1,000 calls and 2.30 million tokens**.
- **Index building: 1.95M tokens** across all builds. The latest Mumbai build was 370,192 tokens (521 texts).
- **Experiments and evaluation:** about 0.34M.
- **Live user searches:** about 3,400 tokens (0.15%). A typical query is 20–150 tokens.
- The live total is at `GET /api/audit/model-calls`. **Raw text is never logged.**

---

## 5. How a search works, step by step

**Discover** (for example "a seaside promenade for an evening walk", in Mumbai scope):
1. The browser sends the text and the confirmed filters to `POST /api/search/discover`. GPS, if used, is a filter only.
2. The server checks the rate limit (30 per minute per IP) and that the index is loaded.
3. **Param 2 call:** the text plus the instruction gives one 2,048-number vector. The text is not logged.
4. **Eligibility mask**, built with no model:
   - Kind (places and towns by default), category, state, and the Mumbai boundary.
   - Neighbourhood, map rectangle, and radius from the origin.
5. **Cosine scores** for all places; ineligible places are dropped.
6. **Sort** by score, ties broken by ID, and take the top 10–50.
7. **Cards** are built from the database: excerpt, photo, nearby features, distance and directions link.
8. **Place-name detection** runs on the text in memory and returns suggestions only.
9. **Response:** results, the "possible candidates" banner and the eligible count.

**Recall** follows the same path, except:
- The pool is the top 200.
- The vector is kept for 30 minutes under a random session ID.
- Each answer (`POST /api/search/refine`) re-filters the same pool by sourced facts **without a model call**.

**Place Twin** fetches the stored vector of the reference place, excludes the place itself, then runs steps 4–7.

---

## 6. The data

### 6.1 Sources (all openly licensed)
| Source | What we take | Licence |
|---|---|---|
| **Wikivoyage** (284 pages, 2,584 listings) | Destinations, listings (see/do), descriptions, coordinates | CC BY-SA 4.0, linked to exact revisions |
| **Wikipedia** | Introductions, full articles (1,736 places), Hindi/Marathi/Tamil intros (1,250) | CC BY-SA 4.0 |
| **Wikidata** | IDs, type (P31), coordinates (P625), multilingual names and aliases, image file names | CC0 |
| **OpenStreetMap** | Nearby features (beaches, forests, lakes, ...), the Greater Mumbai and neighbouring boundaries | ODbL, © OpenStreetMap contributors |
| **Wikimedia Commons** | Photos (1,482 places), shown only with a reusable licence | Per file: CC BY-SA 4.0 (529), CC BY-SA 3.0 (527), public domain (123), CC BY 2.0 (77), ... |

**Not used:** Google Maps, TripAdvisor, review sites, scraping without a licence, paid data.

### 6.2 What is in the database (`data/pata.sqlite`)
- **Places:** 3,076 in total.
  - By kind: places 2,614, activities 180, destinations/towns 282.
  - **2,179 are searchable** and 897 browse-only.
- **By state (total / searchable):**
  - Maharashtra 567 / 449; Kerala 535 / 351; Karnataka 481 / 348; Tamil Nadu 441 / 306.
  - Rajasthan 380 / 259; Uttarakhand 343 / 226; Himachal Pradesh 228 / 159; Goa 101 / 81.
- **Coordinates:**
  - 1,478 from Wikivoyage listings and 1,283 from Wikidata (exact).
  - 315 approximate (town centre). These are shown with a dashed circle and get no directions link.
- **Names:** 15,751 aliases in many languages, for example English 4,783, Tamil 1,526, Hindi 1,384, Malayalam 1,372,
  Kannada 936, Telugu 860, Marathi 847, Bengali 719, Urdu 547.
- **Facts** (for Recall questions): yes/no attributes from two kinds of rule.
  - Name keywords: for example "Fort" in the name → fort.
  - OSM proximity: for example a forest within 1,500 m, or a lake within 1,000 m.
  - Each fact stores its method.
- **Nearby features:** 5,913 OSM features around 1,916 places.
- **Categories:** 28. They come from Wikidata type (1,356), Wikivoyage listing type (670), destination pages (282) and
  name keywords (768).
- **Every text** has a source row with its URL, revision, licence, attribution and retrieval time.

### 6.3 How the data is built
- **Fetch:** `scripts/ingest/*` covers Wikivoyage, Wikidata (with a systematic expansion by state and category),
  Wikipedia, Wikipedia list pages, the Mumbai pilot lists, OSM and Commons.
  - Fetching is cached and resumable, and the raw responses are kept.
- **Build places** (`scripts/build_places.py`): normalise, merge duplicates (by Wikidata ID and distance), add
  geographic facts, assign categories and apply the eligibility rules.
- **Descriptions** (`scripts/apply_long_descriptions.py`): the ~1,024-token text from §4.5.
- **Index** (`scripts/build_index.py`):
  - `--dry-run` reports the cost first; only changed text is embedded.
  - `--no-activate` builds a candidate.
  - The output goes to `data/index/<version>/` (`vectors.npy`, `ids.json`, `manifest.json`).
  - `data/index/CURRENT` names the live version.

---

## 7. The Mumbai pilot

- **Boundary:** Greater Mumbai municipal corporation, OSM relation 7888990, with 2 polygons covering the island city
  and suburbs.
- **Shore tolerance:** points within 1.25 km of the boundary count as inside, so beaches, sea forts and promenades on
  the coastline line are included.
  - They are *not* included if they fall inside Thane (OSM 7120000), Mira-Bhayandar (13180677) or Navi Mumbai
    (13180880).
  - Tested: Gateway of India, Girgaon Chowpatty and Aksa Beach are in. Elephanta, Thane, Vashi, Mira Road and Lonavala
    are out.
  - **Elephanta** is treated as a separate nearby destination.
- **The filter is applied before ranking.** "Mumbai" is never added to the query text.
- **Coverage:** 220 places, 185 searchable, 35 browse-only, 3 with approximate coordinates.
  - Districts: South, Fort, South Central, Western Suburbs, North Central, North, Eastern Suburbs.
  - Audit: `evaluation/mumbai/audit_live.json`.
- **Added for the pilot:**
  - Wikivoyage Mumbai/South Central and North Central.
  - 22 places from Wikipedia's "List of tourist attractions in Mumbai" and "Heritage structures in Mumbai".
  - Full-article descriptions for 461 places.
- **Not full coverage.** Many local shrines, markets and neighbourhood spots have no open, licensed source.

---

## 8. How well it works: evaluation

Metrics, in plain words:
- **Hit@k:** how often the right place was in the top *k* results.
- **MRR:** an average of 1/rank. 1.0 means always first; 0.5 means usually second.

### 8.1 Param 2 against non-AI search (62 queries, same data and filters)
| Method | Hit@1 | Hit@5 | MRR |
|---|---|---|---|
| **Param 2 (Drishti)** | **0.274** | **0.484** | **0.366** |
| BM25 (search-engine keyword ranking) | 0.129 | 0.210 | 0.167 |
| TF-IDF keywords | 0.113 | 0.210 | 0.160 |
| Fuzzy character matching | 0.048 | 0.177 | 0.103 |
| Regex name matching | 0.000 | 0.000 | 0.003 |
| Random | 0.002 | 0.007 | 0.006 |

- Param 2 is better on 36 queries and BM25 on 7 (p = 9×10⁻⁶).
- The gap comes from **Hindi, Marathi and Tamil**: keyword search scores MRR 0.01–0.07 there, against 0.27–0.34 for
  Param 2.
- On English, BM25 is slightly better (0.68 vs 0.61, n=11).

### 8.2 Mumbai pilot (32 queries; en 14, hi 8, mr 6, Hinglish 4; team-written, not independent)
| Index · scope | Hit@1 | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|
| Old index · all regions | 0.219 | 0.531 | 0.656 | 0.354 |
| Old index · Mumbai scope | 0.594 | 0.844 | 0.875 | 0.701 |
| **Live index · Mumbai scope** | **0.625** | **0.875** | **0.938** | **0.748** |

- **The geographical filter roughly doubles accuracy.**
- The new data adds coverage: two more targets are findable.
- The top-200 Recall pool contains the target in 94% of queries.
- Ranking takes about 1 ms; a Param 2 query took a median of 70 ms in the evaluation run. Through the full web API the
  median was about 550 ms and p95 about 1.7 s, measured on 16 Dec.

### 8.3 Nationwide sets
- **Web-sourced set:** paraphrased public travelogues and advice threads in Hindi, Marathi, English and Tamil, with
  names masked; 68 answerable queries.
  - Coverage 0.559 (the target is searchable). End-to-end Hit@5 0.162, MRR 0.108.
  - **About half of the remembered places are not in the dataset at all.**
- **Seed set:** team-written before the data was fetched; 30 in the dataset.
  - Hit@1 0.433, Hit@5 0.733, MRR 0.561.

### 8.3a All 22 scheduled languages (17 Dec)
Ten Mumbai queries in English and every Eighth Schedule language (230 queries; written by the team with AI help, not
checked by speakers). Mumbai scope, all kinds, direct cosine:
- **Average over the 22 languages: Param 2 Hit@1 0.51, Hit@3 0.78, MRR 0.66.** The keyword baseline on the same
  queries: Hit@1 0.09, MRR 0.14. English: Param 2 MRR 0.88, keyword 0.93.
- Best: Hindi (MRR 0.80), Sanskrit 0.77, Gujarati 0.76, Urdu 0.74. Weakest: Santali 0.37, Bodo 0.50, Kashmiri 0.50,
  all three in translations we are least sure of.
- Most-missed: Powai Lake (other Mumbai lakes also have hills and crocodiles) and Gateway of India (Ferry Wharf, where
  island boats leave, often wins).
- **Names:** Wikidata names now exist for 20 of the 22 languages (Bodo and Dogri have none). Typing an exact name
  finds the right place first in 30/30 sampled names per language (Santali 29/30, Manipuri 14/14).
- Full tables: `evaluation/languages22/README.md`.

### 8.4 Known regressions (disclosed)
- **Mumbai index:**
  - Seed Hit@1 0.500 → 0.433. Marathi "Gateway of India" now loses to the adjacent Ferry Wharf by 0.0006, and "Bibi ka
    Maqbara" loses to Raudat Tahera.
  - In the Mumbai set, a Hinglish query fell from rank 4 to 9.
- **Long-description index:** web test-split MRR 0.132 → 0.119. Two Marathi Discover queries lose to generic town
  records.

### 8.5 Honesty notes
- **No independent volunteer evaluation was done.** The web queries are paraphrases written with AI help, and the
  Mumbai set was written by the team.
- Hinglish is barely measured.
- The no-match threshold could not be calibrated, so results are always "possible candidates".
- Every activation decision is recorded in `evaluation/index_decision_*.json`, with a rollback path.

---

## 9. Strengths

1. **Truly multilingual without translation.** Hindi, Marathi and Tamil descriptions find English-sourced places. This
   is where keyword search fails completely (§8.1).
2. **Describe, don't name.** It works from experiences and half-remembered fragments, not just names.
3. **One model, used well.** Every gain is measured: the instruction, ~1,024-token descriptions and 2,048 dimensions.
   Each decision was made on development data and confirmed on held-out data.
4. **Honest by design:**
   - Results are always "possible candidates".
   - Unknown facts are never used to remove a place.
   - The browse list says it isn't AI-ranked.
   - Regressions are published.
5. **Evidence on every result:** a source excerpt, the exact revision link, a licence and photo credit, and the method
   behind each fact.
6. **The user stays in control.** Filters apply only when confirmed. Detected places are suggestions. The Mumbai scope
   is a visible switch.
7. **Cheap and fast:**
   - About 1 ms ranking on a laptop.
   - About 20–150 tokens per search.
   - Follow-up questions and Place Twin cost nothing.
   - Rebuilds embed only changed text.
8. **Privacy-respecting:** no query logging, GPS never sent to the model, memories never stored, and the font is
   bundled so there are no Google requests.
9. **Resilient:** without the API, browsing, details, Twin and the start screen keep working, and there is no hidden
   fallback model.
10. **Reproducible:** a cached, resumable pipeline; versioned indexes with atomic switching and rollback; 30 automated
    tests.

---

## 10. Shortcomings and limitations

| Area | Limitation | Why | Possible fix |
|---|---|---|---|
| **Coverage** | About half of remembered places (web set) are missing. Villages, small shrines and local spots (e.g. Jivdani Mata temple, Khadshi waterfall) have no open source | Only openly licensed data can be used | Partnerships, community contributions, state tourism open data (§14) |
| **Mumbai coverage** | 185 searchable places, not the whole city | Same | Same, plus municipal heritage lists |
| **Long memories** | Rambling text dilutes the embedding (MRR 0.36 → 0.04–0.12) | One vector for the whole text; no LLM clue extraction allowed | Per-sentence embeddings with approval; UI guidance today |
| **Near-duplicates** | Adjacent records compete (Ferry Wharf vs Gateway of India) | Wikivoyage lists sub-spots separately | Merge rules for adjacent listings |
| **Generic records** | Town pages and short vague listings sometimes beat specific places (e.g. "koi dhyan karne ki jagha" → Dharavi first) | Broad or thin text sits near vague queries; Hinglish is Param 2's weakest language | Neighbourhoods moved to an "area" kind outside the default (17 Dec, metrics unchanged); short-query hint; hubness correction needs organizer approval |
| **Confidence** | No reliable "no match" threshold | Too little development data | More labelled queries |
| **Distances** | Straight-line, not road distance or time | No routing service | Self-hosted OSRM (§14) |
| **Facts for questions** | Rule-based (name keywords, OSM proximity); can be wrong or missing | No model allowed to read text for facts | Curated facts; Wikidata properties |
| **Photos** | 1,482 of 3,076 places have one | Only reusable licences are shown | More Commons matching |
| **Transliterated text** | Hindi written in Tamil (or other non-native) script, e.g. "ஏக் ஈஸி ஜகா ஜஹான் பே ஹம் தியான் கர் சாகே", gives unrelated results | Param 2 reads Tamil script as Tamil; the words aren't Tamil. Transliteration models are not allowed | Write in Tamil, Hindi (Devanagari) or Hinglish (Latin letters) |
| **Languages** | Interface fully in 3 languages, core strings in 16 more (not yet reviewed by speakers); Bodo, Kashmiri, Manipuri, Santali not offered. Search measured in all 22 with only 10 team-written queries each | Time; no native speakers on the team | Native-speaker review and test sets |
| **Evaluation** | No independent user study; paraphrased and team-written queries | Time | A volunteer study |
| **OSM features** | 325 of 461 map cells fetched | Public Overpass servers overloaded | Refetch or a self-hosted extract |
| **Deployment** | Local demo only; sessions in memory; single process | Hackathon scope | Cloud deployment with a session store |
| **No live data** | No prices, hours, crowds, closures or accessibility | Not in open sources | Integrations (§14) |
| **API dependency** | New searches stop when the Param 2 key expires (17 Dec 18:00 IST) | Single-model rule; no fallback | A self-hosted Param 2, if BharatGen releases one |
| **Copy of source text** | Evidence excerpts are CC BY-SA, so derived text must stay share-alike | Licence | Already handled via attribution |

---

## 11. Privacy, security and compliance

- **Privacy notice** before the first search, in English, Hindi and Marathi. It names everything that leaves the
  browser: the description goes to Param 2; map tiles and photos load from OSM and Wikimedia, which see the user's IP.
- **What is not stored or sent:**
  - **Query text is never logged.** The access log is off and the audit table has no text.
  - Recall memories are not stored. Only the vector is kept in memory for 30 minutes.
  - GPS is used only for distance filtering and **never sent to Param 2**.
- **Feedback** ("This is the place") is anonymous and never changes the index.
- **Credentials:**
  - The API key lives only in the server-side `.env` (chmod 600, git-ignored).
  - It is never in the frontend bundle, logs or git history.
  - The endpoint hostname, which is not a credential, appears in two early commits; this is disclosed.
- **Abuse control:** 30 searches per minute per IP; input length caps (1,000 / 5,000 characters).
- **Competition rules:** Param 2 is the only model.
  - No fusion, re-ranking, hubness correction or secondary ranking stages.
  - Keyword methods are used only as baselines.
- **Disclosures:**
  - Some code was written before the official start, and two contract-check API requests were made at 16:57 IST on
    16 Dec.
  - Git history is unmodified.
  - Organizer approval is still pending for the pre-start work, Place Twin's stored vectors and keeping vectors after
    the API window (`docs/organizer_questions.md`).

---

## 12. Architecture and engineering details

```
Browser (React 19 + TypeScript + Vite + Leaflet)
   │  JSON over HTTP (local, port 8765)
FastAPI server (Python, uvicorn, no access log)
   ├─ param2.py ─────────────► BharatGen Param 2 /embeddings   (the only model)
   ├─ retrieval.py   in-memory NumPy index: 2,179 × 2,048 float32, eligibility masks, cosine, tie-break
   ├─ geo_boundary.py  Greater Mumbai polygon test + shore tolerance + neighbour exclusion
   ├─ refinement.py  three-state facts, question choice, strict-only removal
   ├─ locations.py   deterministic multilingual place-name detection (suggestions only)
   ├─ sessions.py    Recall sessions: query vector in RAM, 30-min expiry
   └─ places.py      cards, details, evidence, photos (SQLite)
SQLite (data/pata.sqlite): places, aliases, sources, attributes, landmarks, images, model_calls, feedback, meta
Index files (data/index/<version>/): vectors.npy, ids.json, manifest.json; CURRENT = live version
```

- **Index safety:**
  - On load, vectors whose text hash doesn't match the database are dropped, so a stale vector can never be served.
  - Activation is a one-line `CURRENT` switch.
  - The database is swapped with SQLite's backup API, never by copying a live WAL-mode file. Copying the file caused a
    one-minute outage once, which is now documented.
- **Embedding cache:** content-addressed, keyed by text hash (`data/cache/embeddings.sqlite`). It is for documents
  only; queries are never written to it.
- **Rollback kept:** previous index versions and database backups in `data/baseline/`.
- **Tests:** 30 automated backend tests (`pytest backend/tests`). They cover:
  - The adapter refusing undocumented fields; truncation refusal; Recall length limits.
  - Stale-vector dropping; the Mumbai boundary in/out cases; Recall keeping its scope.
  - The browse endpoint making no model call; API behaviour without a key; and more.
- **Run it:** `bash scripts/serve.sh` (port 8765). For development, `cd frontend && npm run dev`.

---

## 13. API reference

These are local routes, not provider endpoints.

| Method · route | What it does | Model call? |
|---|---|---|
| `GET /api/health` | Index and key status, limits | No |
| `GET /api/coverage` | Counts by state, category and source; Mumbai counts and neighbourhoods | No |
| `GET /api/browse?scope=&category=` | Start-screen list (photo first, A to Z) | No |
| `GET /api/places?q=` | Name and alias lookup | No |
| `GET /api/places/{id}` | Full place details and evidence | No |
| `GET /api/questions` | The 10 Recall questions in a language | No |
| `POST /api/search/discover` | Discover search | **Yes** (1 query) |
| `POST /api/search/recall` | New Recall search, starts a session | **Yes** (1 query) |
| `POST /api/search/refine` | Answer questions, switch the region view | No |
| `POST /api/search/similar` | Place Twin | No (stored vector) |
| `POST /api/compare?a=&b=` | Raw cosine between two places | No |
| `POST /api/feedback` | Anonymous "this is the place" / "none of these" | No |
| `GET /api/audit/model-calls` | Model-call totals, without text | No |

---

## 14. What we could integrate with

| Integration | What it adds | Notes |
|---|---|---|
| **Self-hosted OSRM or GraphHopper** (OpenStreetMap roads) | Road distance and travel time instead of straight-line | Private (no third party sees GPS); needs a ~GB-scale India road extract |
| **State tourism boards and MTDC open data** | Official places, timings, events | Needs licences or partnerships |
| **ASI (Archaeological Survey of India) monument lists** | Protected monuments with IDs | Public lists; licence to check |
| **BMC / MMRDA heritage lists** | Mumbai's graded heritage structures | Fills Mumbai gaps |
| **data.gov.in** | Government datasets (e.g. places of worship, parks) | Open Government Data licence |
| **Bhashini (Government of India language platform)** | Voice input in Indian languages | Adds a speech model, so it needs organizer approval under the current rules |
| **Indian Railways / Mumbai local train station data** | "Near which station?" filters, which suit Mumbai memories | Open station coordinates exist in OSM |
| **Wikimedia Commons uploads** | More photos via community uploads | Same licence flow as today |
| **OpenStreetMap editing** | Users add missing places and the data improves for everyone | Contributions go to OSM, not to us |
| **Google Maps / Apple Maps deep links** | Already used for directions | No data copied |
| **Accessibility data (Wheelmap / OSM `wheelchair` tags)** | Wheelchair-friendly filters | Available in OSM |
| **Weather and season APIs (IMD)** | "Best in monsoon" hints | Must be shown as separate data, not mixed into ranking |
| **School and college trip platforms** | Educational discovery by subject | Use-case partnership |
| **Heritage walk organisers and local guides** | Curated, verified local places | Licensed contributions |

---

## 15. Future ideas

**Product**
- **Road distance and travel time** with a self-hosted router.
- **Voice input** for people who don't type comfortably (needs approval for a speech model).
- **Photo of the memory:** "find the place in this old photo" (needs approval for an image model).
- **Collections and trips:** save candidates, share a list, plan a day route.
- **"Near a station" filter** for Mumbai locals; neighbourhood guides; heritage walks built from nearby results.
- **Community additions:** users suggest missing places with sources and photos, moderated, with licences recorded.
- **Offline mode** for travellers: browsing and Place Twin already work without the API.
- **More interface languages:** Tamil, Kannada, Malayalam, Telugu, Bengali, Gujarati, Punjabi. Aliases already exist in
  these scripts.

**Search quality** (each needs measurement and, where the rules require, organizer approval)
- Per-aspect embeddings ("architecture", "setting", "history") so long memories don't dilute.
- Merging adjacent duplicate records.
- Calibrated confidence ("strong match") once there is enough labelled data.
- Hubness correction for generic town pages.

**Coverage: what Drishti becomes with complete data**
- Today's main limit is **data, not the model**. Most failed memories fail because the place isn't in the dataset.
- With licensed data for every temple, waterfall, fort, market and lake in India, and descriptions in many languages,
  Drishti could answer "that temple by a lake where we stopped on the way to my grandmother's village" for anyone, in
  their own language.
- The search engine wouldn't change: the same embeddings, filters and cosine ranking.

**Platform**
- Cloud deployment with a shared session store, monitoring, and per-user rate limits.
- A public API for travel apps, schools and heritage organisations.
- A self-hosted Param 2 (if BharatGen releases weights) to remove the API dependency.

---

## 16. Glossary

| Term | Meaning |
|---|---|
| **Embedding** | A list of numbers (here 2,048) representing the meaning of a text. Similar meanings give similar lists |
| **Cosine similarity** | How close two embeddings are in direction (1 = identical meaning, 0 = unrelated) |
| **Instruction** | A short task description Param 2 accepts with queries ("Retrieve text based on user query.") |
| **Token** | A piece of a word that the model counts; about 3.4 characters in English or Hindi |
| **Searchable / browse-only** | In the semantic index / visible but with too little text to embed |
| **Eligibility filter** | A yes/no rule applied *before* ranking (scope, category, distance, ...) |
| **Hit@k / MRR** | Accuracy metrics: in the top *k* / average of 1 ÷ rank |
| **Dev / held-out split** | Queries used to make decisions / queries kept aside to check them honestly |
| **Scope** | Mumbai pilot or all covered regions |
| **Index version** | A frozen set of place vectors (e.g. `v20261217T080943Z`); `CURRENT` names the live one |
| **WAL** | SQLite's write-ahead log; why a live database must be copied with the backup API |

---

*Related documents: [`README.md`](../README.md), [`PROJECT_SUMMARY.md`](../PROJECT_SUMMARY.md),
[`docs/model_calls.md`](model_calls.md), [`docs/param2_capability_evaluation.md`](param2_capability_evaluation.md),
[`docs/limitations.md`](limitations.md), [`docs/licenses.md`](licenses.md), [`docs/organizer_questions.md`](organizer_questions.md),
[`evaluation/README.md`](../evaluation/README.md), [`evaluation/mumbai/`](../evaluation/mumbai/).*
