# Drishti (दृष्टि): everything in one file

*Generated 17 Dec 2026, 16:49 IST by `scripts/combine_docs.py` from the project documents. Part 1 is the complete guide;
Part 2 is the current status and to-do list; Part 3 is how to run it; the appendices are the detailed documents
copied verbatim. Drishti was called **Pata** until 17 Dec 2026, so older documents in the appendices use that name.*

**Contents:** [Part 1: Complete guide](#part-1-complete-guide) · [Part 2: Status, issues and to-do](#part-2-status-issues-and-to-do) · [Part 3: Run it](#part-3-run-it) · Appendices: [A. Questions for the organizers and the pre-start disclosure](#appendix-a-questions-for-the-organizers-and-the-pre-start-disclosure) · [B. Param 2 capability evaluation (all experiments)](#appendix-b-param-2-capability-evaluation-all-experiments) · [C. Evaluation method and results](#appendix-c-evaluation-method-and-results) · [D. Every model call](#appendix-d-every-model-call) · [E. Limitations, decisions and trade-offs](#appendix-e-limitations-decisions-and-trade-offs) · [F. Data and software licences](#appendix-f-data-and-software-licences) · [G. Data sources](#appendix-g-data-sources) · [H. Offline mode and API expiry](#appendix-h-offline-mode-and-api-expiry) · [I. Architecture diagram](#appendix-i-architecture-diagram) · [J. Mumbai showcase examples (real API outputs)](#appendix-j-mumbai-showcase-examples-real-api-outputs)

---

# Part 1: Complete guide


*Written 17 Dec 2026, ~15:05 IST, from the code, database and evaluation files in this repository. Every number is a
measured value with its source given. "Drishti" means vision or sight. The project was called **Pata** until 17 Dec;
the repository folder, git history and internal names (`PATA_*` settings, `data/pata.sqlite`) still use the old name.*

---

## Contents of Part 1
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

*Related documents: [`README.md`](README.md), [`PROJECT_SUMMARY.md`](PROJECT_SUMMARY.md),
[`docs/model_calls.md`](docs/model_calls.md), [`docs/param2_capability_evaluation.md`](docs/param2_capability_evaluation.md),
[`docs/limitations.md`](docs/limitations.md), [`docs/licenses.md`](docs/licenses.md), [`docs/organizer_questions.md`](docs/organizer_questions.md),
[`evaluation/README.md`](evaluation/README.md), [`evaluation/mumbai/`](evaluation/mumbai).*

---

# Part 2: Status, issues and to-do

*From `PROJECT_SUMMARY.md`.*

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

### 2.1d All 22 scheduled languages (17 Dec, ~16:00–16:20 IST)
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

---

# Part 3: Run it

*From `README.md`.*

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

---

# Appendix A: Questions for the organizers and the pre-start disclosure

*Verbatim from `docs/organizer_questions.md`.*

Send through the official Techfest doubt channel. **None of these has been answered yet. We do not claim compliance
has been confirmed.** Until an answer arrives, Pata runs the safe baseline: user-confirmed eligibility filters → Param 2
embeddings → direct cosine → stable ID tie-break. Each feature that depends on an answer has a server-side switch
(`.env`, no code change), listed under each question.

---

### 1. Work done before the official start (18:00 IST, 16 Dec 2026). Is this acceptable?
These facts come from git history, the raw-data cache timestamps and the assistant session log. They are stated in full:

| Time (IST, 16 Dec) | What happened | Evidence |
|---|---|---|
| ~16:49–17:58 | **Code was written before the start**, at the team's direction: ingestion connectors, Param 2 adapter, retrieval, refinement, UI and docs. It used no competition data. | commits `6bbc4ba` (17:12:55), `fbeb4f5`, `1e26253` (17:15:57) |
| **16:57** | **Two requests to the competition API before the start**, as a contract smoke test with the key we had been given: one `POST /embeddings` with a short fixed English test sentence (not place data), and one `GET /models`. This is how we learned the 2048-dim, L2-normalised output. These calls went through `curl`, so they are **not** in the `model_calls` table. | assistant session log |
| 17:15 | Integration test against a synthetic fixture database with a **stub** embedder in the test process (no API call). | `backend/tests/integration_fixture.py` |
| **18:00:27** | First public-data download (Wikidata SPARQL). Every cached raw response is dated after 18:00. | `retrieved_at` in `data/raw/*/*.json` |
| 18:17 | First logged Param 2 call (document indexing). All 340+ logged calls are after the start. | `model_calls` table (`GET /api/audit/model-calls`) |

**Question:** Is pre-start code acceptable? Is the two-request contract smoke test at 16:57 acceptable? If not, what
remedy do you want: disclosure only, removing pre-start commits from judging, or something else? We will **not** rewrite
git history unless you ask us to.

### 2. Place Twin compares stored document vectors. Is that allowed?
Place Twin (and `/api/compare`) uses the **stored Param 2 vector of the reference place's description** as the query, with
no new model call, and ranks other places by direct cosine. The API exposes no query/document task mode, so we cannot
re-embed "as a query". **Is document-to-document similarity of stored Param 2 vectors permitted?**
*Switch:* `PATA_FEATURE_TWIN=0` turns off Place Twin, compare and "Find similar" (API returns 403, UI hides them).

### 3. May we keep embedding vectors after the API window?
Pata stores 2048-dim document vectors (`data/index/v*/vectors.npy`) and an evaluation-query vector cache
(`evaluation/private/query_vectors.sqlite`). **May they be kept after 17 Dec 18:00 IST for judging and offline
demonstration? Must they be deleted, and when?** If deletion is required, the procedure is in `docs/offline_mode.md`.

### 4. How will judges test after the API expires?
Fresh Discover and Recall queries need Param 2. After expiry, Pata shows an explicit "Param 2 unavailable" state (no fallback
model). Browsing, name lookup, filters, place details and (if Q2/Q3 allow) Place Twin still work from stored data.
**Will judges get extended API access, should we provide a recorded walkthrough, or should judges run their own key?**

### 5. Is aspect aggregation (multiple Param 2 vectors per place) allowed?
Not implemented. A "Place DNA" variant would embed several aspect texts per place (history, nature, activities) and
combine their similarities. **Would combining several Param 2 similarities count as a prohibited re-ranker or score fusion?**
We will not build it without an explicit yes.

---

### Other open points (lower priority)
6. Are deterministic **eligibility rules** permitted? These are rules over source metadata that decide which records are
   searchable: (a) the thin-record threshold (≥160 chars of source text) and (b) rule D1 (approximate town-centre position
   with no Wikidata identity → browse-only). Both were chosen on development splits only. Neither changes any score.
7. Is the **visible Kind filter with a default** (places and towns, activities excluded until the user picks "All") a
   user-confirmed filter in your sense? *Mitigation:* the filter is always visible and one click changes it.
8. Is **deterministic clue questioning** permitted: Yes/No/Don't-remember questions over verified source facts, which only
   remove candidates whose verified fact contradicts a "certain" answer? *Switch:* `PATA_FEATURE_REFINEMENT=0`.
9. Is **deterministic place-name detection** permitted? It works by dictionary match of state and town names, and is
   offered as a "Search near X?" suggestion that applies only after the user clicks Yes. *Switch:* `PATA_FEATURE_LOCATION_DETECTION=0`.
10. Is a **keyword-overlap baseline used only in evaluation** acceptable? It is never part of the product.
11. What is the official API contract: model version, task mode or instruction prefix, token limit, batch limit, rate limit,
    quota, caching rules? We observe 2048 dimensions and L2-normalised output, and batches of 16 work.

---

# Appendix B: Param 2 capability evaluation (all experiments)

*Verbatim from `docs/param2_capability_evaluation.md`.*

All numbers below were measured on the competition endpoint. Nothing in this document comes from the model card unless
it says so. Dev and held-out results are kept apart: every configuration choice was **fixed on dev before the held-out
queries were scored**, and the fixed decision was committed first (git history shows the order).

Model: **BharatGen Param 2 Embedding** (`param2-embedding`). This is the only model Pata uses. Ranking is direct cosine
similarity with a stable ID tie-break, after filters the user confirms. There is no re-ranker, no fusion and no second
model.

### 1. What the documentation says, and what we verified

| Item | Model card / docs | Verified on the competition endpoint |
|---|---|---|
| Endpoint | OpenAI-style `/embeddings` | `POST {base}/embeddings`, `{"model","input":[...]}`, HTTP 200 |
| Output | 2048-d, L2-normalised | 2048-d, norm 1.0 (every call is validated) |
| Max input | 2048 tokens | **2048. Longer inputs are silently truncated** (§3) |
| Query instruction | `BOS + "<instruction>: " + text`, documents get none; recommended `Retrieve text based on user query.` | `"instruction"` request field **is applied**: HTTP 200, +7 tokens, query vectors change (cos 0.90 / 0.94 plain vs instruction) |
| Smaller dims | 1024/512/256: keep the first N values and re-normalise, or pass `"dimensions": N` | `"dimensions":1024` returns 1024-d, identical to prefix truncation (cos 1.000) |
| Determinism | – | Re-embedding the same text gives cos 1.000 (n=20) |
| Usage reporting | – | `usage.prompt_tokens` per request; `usage.cost` = 0.0001 per token |
| Tokenizer | In the gated Hugging Face repo (licence acceptance needed) | Not downloaded. All token counts here are the **API's own** counts |

Probe: `scripts/experiments/probe_instruction.py` → `evaluation/param2/endpoint_probe.json`. The adapter only accepts
the documented request fields (`instruction`, `dimensions`); anything else raises, and a test covers this.

Measured characters per token (API counts, one request per script): English 3.36, Hindi 3.43, Marathi 3.53,
Tamil 3.54, romanised Hinglish 2.52 (synthetic sample).

### 2. Query instruction (Priority 1): ADOPTED in production

Arms: **A** has no instruction (the old production setting). **B** sends `instruction="Retrieve text based on user
query."` with queries only. Documents and index are unchanged (production index `v20261216T164408Z`, product default
filters).

Decision rule, fixed in advance: adopt B if pooled **dev** MRR improves and pooled dev Hit@5 does not drop. The decision
was committed (9701b5e) before any held-out query was embedded.

| Split | Arm | n | Hit@1 | Hit@5 | Hit@10 | Hit@20 | MRR | Max top-10 appearances of one record (hub) |
|---|---|---|---|---|---|---|---|---|
| **Dev** | A | 23 | 0.174 | 0.565 | 0.565 | 0.739 | 0.352 | 22 |
| **Dev** | **B** | 23 | **0.348** | **0.696** | **0.739** | **0.783** | **0.489** | 11 |
| **Held-out** | A | 30 | 0.067 | 0.200 | 0.333 | 0.433 | 0.148 | 24 |
| **Held-out** | **B** | 30 | **0.133** | **0.433** | **0.533** | **0.633** | **0.276** | 17 |

Held-out by language (B vs A, MRR):
- English: 0.36 vs 0.30
- Hindi: 0.26 vs 0.16
- Marathi: 0.24 vs 0.04
- Tamil (n=3): 0.35 vs 0.06
- Hinglish: n=1, no hit in either arm

On dev, Tamil MRR fell (0.58 → 0.46, n=4).

Median latency: plain 1,601 ms, with instruction 1,769 ms (shared endpoint; network-dominated).

Files: `evaluation/param2/instruction_experiment_{dev,heldout}.json`.

**Production change:** `PARAM2_QUERY_INSTRUCTION` defaults to the documented string, and Discover and Recall send it.
Setting it to empty restores the old behaviour. Re-indexing was not needed.

### 3. Context length (Priority 2)

Method: `scripts/experiments/test_context_length.py` → `evaluation/context_length_results.json`.
- For each target length, two documents were built from the same prefix of real place text (neutral museum and park
  descriptions). They differ only in a final clue sentence: an island reached by ferry, or a hilltop reached by steps.
- If the two vectors are identical, the end of the text was not read.
- One query ("a temple on an island that we reached by ferry boat", with the instruction) checks whether the final clue
  still moves the ranking.
- Exactly one request was sent above the limit.

| Target | Chars | API tokens | Status | ms | cos(island, steps) | Query prefers island doc | Read to the end? |
|---|---|---|---|---|---|---|---|
| 128 | 406 | 125 | 200 | 72 | 0.9787 | yes (0.535 vs 0.450) | yes |
| 512 | 1,703 | 504 | 200 | 66 | 0.9953 | yes (0.415 vs 0.378) | yes |
| 1024 | 3,430 | 1,003 | 200 | 123 | 0.9992 | yes (0.422 vs 0.407) | yes |
| 1800 | 6,045 | 1,800 | 200 | 74 | 0.9998 | yes (0.448 vs 0.442) | yes |
| 2000 | 6,713 | 1,980 | 200 | 287 | 0.9997 | yes (0.450 vs 0.443) | yes |
| ~2300 | 7,728 | **2,048 (capped)** | **200** | 79 | **1.0000** | **no (tie)** | **no: silently truncated** |

Findings:
1. The 2048-token limit is real.
2. Past it, the endpoint **does not reject** the request. It returns HTTP 200, reports `prompt_tokens = 2048` and ignores
   the rest.
3. A single final sentence still moves the ranking right up to ~2,000 tokens, but its effect shrinks steadily with
   length: the query's preference fell from +0.085 to +0.007. A successful call does not mean the detail was "understood".

**Production consequence:** see §7 (Long Memory Search: never silently truncated).

### 4. Needle in a haystack (Priority 3): synthetic diagnostic

Method: `scripts/experiments/needle_in_haystack.py` → `evaluation/needle_results.json`, heatmap
`evaluation/needle_heatmap.svg`.
- **Haystack:** real, licensed place descriptions on neutral topics (museums, parks), filtered so they contain no clue
  words.
- **Needle:** one constructed sentence (mirror-covered ceiling; railway bridge in front of a waterfall; tidal island
  fort; deep stepwell), placed at the beginning, middle or end.
- **Candidates:** 8 per query (4 clue documents plus 4 controls: the same filler with no clue).
- **Queries:** one per clue in English, Hindi, Marathi, Tamil and Hinglish, written by the assistant and clearly
  synthetic, with the production instruction.
- Chance MRR is 0.34.

MRR of the clue document (n = 20 per cell: 4 clues × 5 languages):

| Length (tokens) | Beginning | Middle | End |
|---|---|---|---|
| ~128 | 0.975 | 0.967 | 0.942 |
| ~512 | 0.942 | 0.653 | 0.797 |
| ~1024 | 1.000 | 0.792 | 0.779 |
| ~1800 | 0.749 | 0.737 | 0.743 |

Mean similarity margin (target minus the same text without the clue) by length: 128: 0.138, 512: 0.065, 1024: 0.044,
1800: 0.016.

By language (MRR):

| English | Hindi | Marathi | Tamil | Hinglish |
|---|---|---|---|---|
| 0.891 | 0.872 | 0.882 | 0.782 | 0.772 |

Readings:
- A single detail is found well above chance at every length and position.
- Its weight dilutes as text grows. Earlier positions hold up best up to ~1k tokens, and at ~1.8k position matters
  little because everything is diluted.
- Cross-language matching (Hindi, Marathi, Tamil and Hinglish queries against English documents) stays well above
  chance. Tamil and Hinglish are weakest.
- This is a synthetic diagnostic. It does not measure Pata's real data.

### 5. Place description length (Priority 4)

Method: `scripts/experiments/description_pilot.py`.

**Pilot set (60 documents):**
- The searchable targets of the evaluation queries, plus their strongest competitors (the documents the current index
  ranks above them).
- Targets and competitors are rewritten the same way, so a longer text cannot win just because only the target changed.
- All other documents keep their production vectors.
- Index `v20261216T173513Z` (1,906 places), production query encoding.

**Text construction:**
- Fixed order of verified sources: name and category line, then Wikivoyage, the English Wikipedia lead, descriptive
  Wikipedia sections (architecture, geography, ...), then history, then other sections, then Wikidata aliases.
- Cut at a sentence boundary under each token cap.
- Nothing is invented or padded. Places with little source material stay short: median 1,091 chars on dev, so many
  pilot places never reach the larger caps. Actual lengths are recorded.

**Dev** (n = 22 queries; the decision was fixed in `evaluation/description_decision_frozen.json` before held-out):

| Variant | Hit@1 | Hit@5 | Hit@10 | Hit@20 | MRR | Better / worse queries vs B | Indexing tokens (60 docs) |
|---|---|---|---|---|---|---|---|
| B (production text) | 0.364 | 0.682 | 0.727 | 0.727 | 0.488 | – | – |
| L128 | 0.227 | 0.545 | 0.727 | 0.773 | 0.375 | – | 4,844 |
| L512 | 0.364 | 0.727 | 0.773 | 0.818 | 0.518 | 6 / 2 | 15,893 |
| **L1024** | **0.409** | **0.727** | **0.773** | **0.818** | **0.553** | **6 / 2** | 25,205 |
| L1800 | 0.409 | 0.727 | 0.773 | 0.909 | 0.558 | 6 / 5 | 38,423 |
| E_native (+ Hindi / state-language Wikipedia lead) | 0.318 | 0.682 | 0.773 | 0.818 | 0.468 | 4 / 1 | 9,401 |

**Held-out** (validation + test, n = 37 queries; a separate 60-document pilot built the same way from the held-out
queries; only the frozen choice was tested):

| Variant | Hit@1 | Hit@5 | Hit@10 | Hit@20 | MRR | Better / worse |
|---|---|---|---|---|---|---|
| B | 0.108 | 0.297 | 0.378 | 0.541 | 0.210 | – |
| **L1024** | **0.270** | **0.405** | **0.432** | 0.541 | **0.335** | **17 / 6** |

Held-out by language (MRR, B → L1024):
- Hindi (n=16): 0.191 → 0.456
- Marathi (n=11): 0.139 → 0.169
- English (n=6): 0.356 → 0.362
- Tamil (n=3): 0.345 → 0.344

Hub concentration did not change (max 9 top-10 appearances in both).

Readings:
- The gain comes from **useful evidence, not length itself**. Truncating to 128 tokens hurts. Beyond ~1k tokens
  (L1800) nothing more is gained, regressions increase, and the needle test shows the dilution.
- Native-language Wikipedia leads did not help, so they are not adopted.

**Status:** L1024 met its pre-registered confirmation rule. A full index was then built:
- 2,129 places, including the coverage expansion.
- L1024 text was used wherever the English Wikipedia article had been downloaded; 464 places whose articles were not
  downloaded before the deadline keep the short text.
- Cost: 945,914 tokens.

It was evaluated against the production index, both with the query instruction:

| | Production v20261216T164408Z | **New v20261217T063519Z** |
|---|---|---|
| Seed dev, in corpus: Hit@1 / Hit@5 / MRR (n=13) | 0.538 / 0.923 / 0.692 | **0.692 / 0.923 / 0.790** |
| Seed test, in corpus: Hit@1 / Hit@5 / Hit@20 / MRR (n=17) | 0.118 / 0.588 / 0.882 / 0.342 | **0.412 / 0.706** / 0.824 / **0.533** |
| Web v1.1 coverage of answerable targets (n=68) | 0.397 | **0.559** |
| Web end-to-end Hit@1 / Hit@5 / Hit@20 / MRR | 0.074 / 0.147 / 0.191 / 0.104 | 0.059 / **0.162 / 0.221 / 0.108** |
| Web end-to-end MRR: dev / validation / test | 0.105 / 0.015 / 0.132 | **0.120 / 0.045** / 0.119 |
| Web end-to-end Recall Hit@5 · Discover Hit@5 | 0.075 · 0.273 | **0.113** · 0.182 |

- Per query on the web set, 13 got better and 5 got worse.
- Two seed targets were merged into Wikidata records with new IDs (same name and coordinates) and were remapped.
- **Activated 17 Dec, 12:10 IST.** The previous index stays on disk for rollback.
- **Regressions:** two Marathi Discover queries now lose to generic town records (Pune, Panhalekaji), and seed test
  Hit@20 fell slightly.
- Record: `evaluation/index_decision_v20261217T063519Z.json`.

### 6. Embedding dimension (Priority 6): keep 2048

Method: `scripts/experiments/dimension_ablation.py` → `evaluation/dimension_ablation.json`. Cached vectors only, with
**no model calls**. Query and document vectors are prefix-truncated and re-normalised, which matches the server's
`dimensions` output exactly.

Setup: production index (1,246 vectors) with production query encoding.

| Dims | Index size (float32) | Search matmul per query | Dev MRR | Dev Hit@5 | Held-out MRR | Held-out Hit@5 |
|---|---|---|---|---|---|---|
| **2048** | 10.3 MB | 0.031 ms | **0.489** | **0.696** | **0.276** | **0.433** |
| 1024 | 5.2 MB | 0.009 ms | 0.478 | 0.696 | 0.268 | 0.400 |
| 512 | 2.6 MB | 0.005 ms | 0.415 | 0.652 | 0.217 | 0.367 |
| 256 | 1.3 MB | 0.003 ms | 0.353 | 0.522 | 0.194 | 0.367 |

Marathi suffers most from truncation (dev Hit@5 0.6 → 0.0 at 256). Search time and memory are negligible at Pata's
scale, so **2048 stays**.

### 7. Long Memory Search (Priority 5)

**Implementation:**
- Recall accepts multi-paragraph memories up to **5,000 characters**. That stays under 2,048 tokens for every measured
  script; romanised Hinglish is densest at ~2.5 chars per token.
- The page shows a live character count and an estimated token count, and after a search the exact count the API
  reported.
- Because the endpoint truncates silently (§3), the backend checks `usage.prompt_tokens`. If it reaches the limit, the
  search is **refused** (HTTP 413, `input_too_long`) with a request to shorten. The vector of a truncated text is never
  used.
- Discover keeps its 1,000-character limit.
- Everything else is unchanged: user-confirmed filters, refinement questions, source-backed explanations, the cautious
  "possible candidates" wording and the privacy notice. Raw queries are not logged; only token counts go to the audit
  log.

**Short vs detailed memories (synthetic diagnostic):** `scripts/experiments/long_memory_eval.py` →
`evaluation/long_memory_results.json`.
- No naturally long memories with ground truth were available: every web-sourced Recall query is a short paraphrase.
- So each real Recall query (n = 47, all splits) was kept verbatim and surrounded with generic, place-neutral personal
  narrative written for this test in the query's language ("we went in the school holidays...", food, family). Nothing
  in it comes from the index.

| Variant | Median chars | Hit@1 | Hit@5 | Hit@20 | MRR |
|---|---|---|---|---|---|
| Original memory | 91 | 0.213 | 0.553 | 0.723 | 0.360 |
| Memory first, then ~300 tokens of narrative | 1,147 | 0.064 | 0.191 | 0.362 | 0.121 |
| Narrative, memory, narrative (~300 tokens) | 1,182 | 0.021 | 0.043 | 0.149 | 0.041 |
| ~300 tokens of narrative, then memory | 1,147 | 0.043 | 0.043 | 0.128 | 0.051 |
| ~1,000 tokens of narrative, then memory | 3,544 | 0.021 | 0.043 | 0.149 | 0.041 |

This is a clear negative result. One embedding of a long memory is dominated by whatever most of the text is about.
Pata may not use an LLM to extract clues, or fusion or re-ranking. So the honest response is guidance:
- For memories over 400 characters, the page now advises that details about the place itself help, that personal
  narrative does not, and that the most distinctive details should come first.
- Real long memories usually contain several place details, so this synthetic setting is a pessimistic bound. It is
  still the main limitation of Long Memory Search.

### 8. Token use (experiments)

API-reported prompt tokens logged in `model_calls`:

| Purpose | Tokens |
|---|---|
| experiment_description_pilot | 132,136 |
| experiment_long_memory | 97,212 |
| experiment_needle_docs (+ queries) | 53,812 (+544) |
| evaluation_ablation_documents | 31,342 |
| experiment_context_length | 16,140 |
| experiment_query_instruction (+ latency) | 4,910 (+544) |
| experiment_tokenizer_ratio | 2,828 |
| experiment_param2_probe | 92 |
| **Experiments total** | **≈340k** |

All Pata calls to date total 982k tokens (index builds: 638k).

### 9. Limitations

- **Small samples.** Dev n = 22–23 and held-out n = 30–37 queries; differences of one or two queries move MRR by
  ~0.03–0.05. The 95% intervals are wide. The instruction and L1024 decisions rest on consistent dev **and** held-out
  gains, not on significance tests.
- **Hinglish:** n = 1 held-out query, so effectively unmeasured.
- **Tokenizer:** the official tokenizer is gated, so token counts are the API's own and character estimates are
  per-script averages.
- **Description pilot:** it rewrites 60 documents inside an otherwise unchanged index. The full-index effect can differ,
  which is why a full rebuild is evaluated before any activation.
- **Synthetic diagnostics:** the needle and long-memory tests use constructed sentences. They show mechanisms, not
  user-level accuracy.

### 10. Param 2 vs keyword, fuzzy and regex search (same data, same filters)

Script: `scripts/experiments/baselines_compare.py` → `evaluation/baseline_comparison.json`. It makes no model calls.

Only the scoring method changes. Everything else is identical:
- The live index's 2,129 places.
- The same 62 Discover and Recall queries with a searchable target (seed and web-sourced, all splits).
- The same user-confirmed filters and default place kinds.
- The same stable tie-break and the same metrics.

The keyword methods index every name and alias in every language, which is more text than Param 2 sees, to give them
their best chance. A place with no keyword overlap counts as not retrieved. No other embedding model is compared,
because Pata may use only Param 2.

All queries (n=62):

| Method (no other AI model) | Hit@1 | Hit@5 | Hit@10 | Hit@20 | MRR |
|---|---|---|---|---|---|
| **Param 2 Embedding (Pata)** | **0.274** | **0.484** | **0.516** | **0.581** | **0.366** |
| BM25 (standard search-engine ranking) | 0.129 | 0.210 | 0.258 | 0.290 | 0.167 |
| TF-IDF keyword matching | 0.113 | 0.210 | 0.242 | 0.274 | 0.160 |
| Fuzzy character-trigram matching | 0.048 | 0.177 | 0.226 | 0.323 | 0.103 |
| Regex name/alias matching | 0.000 | 0.000 | 0.016 | 0.032 | 0.003 |
| Random order (exact expectation) | 0.002 | 0.007 | 0.015 | 0.028 | 0.006 |

**Dev vs held-out MRR:**

| Method | Dev (n=22) | Held-out (n=40) |
|---|---|---|
| Param 2 | 0.537 | 0.273 |
| BM25 | 0.196 | 0.150 |
| Regex name matching | 0.005 | 0.001 |

**Per query:**
- Param 2 vs BM25: Param 2 ranks the right place higher in 36 queries, BM25 in 7, and 19 tie (two-sided sign test
  p = 9×10⁻⁶).
- Held-out only: 20 vs 6 (p = 0.009).

**By query language (MRR):**

| Language | n | Param 2 | BM25 | Regex |
|---|---|---|---|---|
| English | 11 | 0.607 | **0.682** | 0.000 |
| Hindi | 23 | **0.344** | 0.010 | 0.000 |
| Marathi | 16 | **0.271** | 0.065 | 0.000 |
| Tamil | 8 | **0.315** | 0.017 | 0.000 |
| Hinglish | 4 | 0.318 | 0.351 | 0.040 |

By mode (MRR): Recall 0.387 vs BM25 0.190. Discover 0.225 vs 0.006 (n=8).

By query set (Hit@5): seed 0.786 vs BM25 0.464. Web-sourced 0.235 vs BM25 0.000.

**Readings:**
- **Keyword and regex search almost never work for Pata's real use.** People describing a place in Hindi, Marathi or
  Tamil share no words with English place descriptions, so BM25 nearly never finds the right place. Regex name matching
  fails by design: in Recall the user doesn't know the name.
- Param 2's multilingual embeddings carry the meaning across scripts.
- **Honest exception:** for English queries, and the 4 romanised Hinglish ones, BM25 is as good or slightly better
  (n=11 and 4), because those queries share words with the English place text.
- These numbers are conditional on the target being in the index. Coverage limits all methods equally.

---

# Appendix C: Evaluation method and results

*Verbatim from `evaluation/README.md`.*

Every number comes from real retrieval runs with direct cosine, the production ranking. Nothing here is fabricated or
tuned on test data.

### Data sets
| Set | File | n | Origin | Use |
|---|---|---|---|---|
| **Seed (dev/stress)** | `evaluation/private/queries.jsonl` (git-ignored); generator in `dev_seed/` | 54 (30 in-corpus) | Written by the AI coding assistant **before any data was fetched**. Not independent user memories | development and stress testing; dev split used for decisions |
| **Web-sourced v1** | `web_sourced/queries_web_v1.jsonl` (built from `annotations_v1.json` by `build_web_eval.py`) | 58 (Recall 40, Discover 13, Twin 5) | Paraphrases of public travelogues and advice threads (see below) | main evaluation; dev / validation / test splits |
| Volunteers | — | 0 | none collected in time | — |

#### How the web-sourced set was made (and what it is not)
- **Sources** (`evaluation/source_manifest.csv`, 33 pages): Hindi travelogues on ghumakkar.com, Marathi travelogues and
  advice threads on maayboli.com, a Tamil blog post, an English personal blog, and Travel Stack Exchange (CC BY-SA).
- **Not reachable:** Reddit (blocked to automated fetching; we respected that), IndiaMike (renders client-side), Team-BHP,
  Quora, MouthShut and BCM Touring (HTTP 403), Tripoto (HTTP 500). No workaround was attempted.
- **Transformation:** an AI assistant read each page and wrote a **short same-language paraphrase** (15–35 words) that keeps
  only details the author actually wrote, and **removes the place name, town names and other revealing proper names**
  (`transformation_type = assistant_paraphrase_name_masked`). No full posts are redistributed and no translation was done:
  a Hindi page yields a Hindi query. Discover and Twin records paraphrase the original poster's request. Their acceptable
  answers are the places **recommended in the replies** (`community_recommended`), resolved against the index.
- These are therefore **not first-hand user queries**. They are realistic memories and requests rewritten by a model.
  `query_origin = web_sourced` is reported separately and is never mixed with volunteer data.
- **Labels are provisional** (`annotation_status = provisional_assistant_annotation`) until a human checks them.
- **Leakage check** (deterministic): character 6-gram containment of each query in every indexed text and source excerpt,
  plus longest common substring. Max containment 0.217. 0 records flagged (threshold 0.5 or ≥40 shared characters).
- **Splits:** grouped by source page **and** by target destination (union-find), so the same page or town never spans two
  splits. Balanced deterministically by SHA-256 order: dev 20, validation 12, test 26.
- **Index status** is re-resolved against the CURRENT index at build time. Against index v20261216T164408Z, of 40 Recall
  records 13 targets are searchable (+1 only through its town record), 21 are absent from the dataset, 4 are browse-only
  and 1 is out of coverage (Gujarat). Absent targets are **coverage
  diagnostics**. They are evaluated as no-match cases and are never added to the index by hand.
- **Gaps:** no Hinglish/romanised-Hindi records were found, only 1 Tamil and 5 English records, only 13 Discover records
  (target 15–25) and 5 Twin records (target 10–15).

### Coverage vs retrieval accuracy (added 16 Dec, 23:00 IST)
Every report now has a `coverage_aware` block and Hit@20:
- **answerable**: the place really exists inside the 8 covered states, whether it is searchable, browse-only or missing from the dataset. Out-of-coverage and no-valid-answer records are excluded.
- **coverage** = share of answerable queries whose target is searchable now.
- **conditional_on_searchable**: Hit@k / MRR only over queries whose target is searchable. This is retrieval quality.
- **end_to_end**: Hit@k over all answerable queries, where a missing target counts as a miss. This is what a user experiences.

Since 16 Dec 23:00 IST the evaluator also applies the **product's default filters**: Kind = places + towns, which every
UI mode sends unless the user changes it. `--no-product-defaults` reproduces the earlier reports.

**Baseline** (index v20261216T164408Z, web v1 records, product defaults; `results/BASELINE_web_v20261216T164408Z_productdefaults.json`):

| | answerable | coverage | conditional Hit@1 / @5 / @10 / @20 | end-to-end Hit@1 / @5 / @10 / @20 |
|---|---|---|---|---|
| all modes, all splits | 54 | 0.444 | 0.125 / 0.292 / 0.333 / 0.458 | 0.056 / 0.130 / 0.148 / 0.204 |

### Failure analysis of web Recall queries (`web_sourced/failure_analysis_v1.json`)
Every web Recall query whose target was not in the top 5 (38 of 40, baseline index) was assigned one primary cause. Missing
and browse-only causes follow by rule from the index status. Causes for searchable targets are manual, provisional
judgements by the assistant, with a written reason for each (`failure_analysis.py`).

| primary cause | n |
|---|---|
| missing destination (not in the dataset) | 21 |
| browse-only destination (in the dataset, not searchable) | 5 |
| insufficient source description (the remembered details are not in the embedded text) | 5 |
| incorrect or ambiguous ground truth (several places fit equally) | 4 |
| generic record dominating | 1 |
| language understanding failure | 1 |
| out of coverage (another state) | 1 |

Generic "hub" listings appear in the top 10 of 23 of the 38 failures, mostly as a secondary cause. **Coverage, not
ranking, is the main limit**, followed by descriptions that lack the physical details people remember. The analysis read all
splits, but it only selects which *class* of source-wide fix to try. Each fix is accepted or rejected on dev metrics, and
no query text or target-specific content is ever added to the index.

### web_v1.1 additions
Added 14 Tamil Recall records, paraphrased from a public first-person Tamil travel series
(Jeyamohan, "அருகர்களின் பாதை", parts 1–5; URLs in `source_manifest.csv`). The v1 splits are **frozen**
(`splits_frozen_v1.json`), so dev decisions already taken stay valid. New records were split by the same grouped
procedure. **Hinglish:** no naturally written Hinglish travel text was found on sites we could read. Reddit, Quora and
IndiaMike, where it is common, block automated reading. Hinglish therefore remains unmeasured on web-sourced data.

### Param 2 capability experiments (17 Dec; full report: `docs/param2_capability_evaluation.md`)
Every configuration choice was fixed on **dev** and committed before **held-out** (validation + test) queries were
scored. Files:

| File | What |
|---|---|
| `param2/endpoint_probe.json` | documented `instruction` and `dimensions` fields: applied / exact |
| `param2/instruction_experiment_{dev,heldout}.json` | query instruction A/B (adopted) |
| `context_length_results.json` | 2048-token limit; silent truncation beyond it; chars/token per script |
| `needle_results.json`, `needle_heatmap.svg` | synthetic needle-in-a-haystack, 5 query languages |
| `description_length_ablation.json` (dev), `description_length_ablation_heldout.json`, `description_decision_frozen.json` | description length pilot |
| `dimension_ablation.json` | 2048/1024/512/256 from cached vectors (no model calls) |
| `long_memory_results.json` | synthetic short vs detailed memory diagnostic |

Coverage-aware web results with the instruction (68 answerable queries; production index vs the 1,906-place expansion
candidate built with the old short descriptions):

| Index | Coverage | Searchable Hit@5 | Searchable MRR | End-to-end Hit@5 | End-to-end MRR |
|---|---|---|---|---|---|
| production v20261216T164408Z | 0.397 | 0.370 | 0.263 | 0.147 | 0.104 |
| expansion v20261216T173513Z (short text) | 0.515 | 0.257 | 0.205 | 0.132 | 0.105 |

The expansion candidate raised coverage but not end-to-end accuracy, so it was **not activated**. The newly covered
places had thin or history-only text, which is what the description pilot addresses.

**Activated 17 Dec, 12:10 IST: `v20261217T063519Z`** (2,129 places, ~1,024-token descriptions). End-to-end web results
improved:
- Coverage 0.559; Hit@5 0.162, Hit@20 0.221, MRR 0.108.
- Seed test MRR 0.342 → 0.533.

Regressions and all numbers: `index_decision_v20261217T063519Z.json` and `docs/param2_capability_evaluation.md` §5.

### Running
```bash
.venv/bin/python evaluation/web_sourced/build_web_eval.py                     # rebuild records, manifest, leakage report
.venv/bin/python scripts/evaluate.py --queries evaluation/web_sourced/queries_web_v1.jsonl --refine-sim --calibrate
.venv/bin/python scripts/evaluate.py --refine-sim --calibrate                  # seed set
.venv/bin/python -m scripts.experiments --queries evaluation/web_sourced/queries_web_v1.jsonl --split dev   # A/B/C/D/K variants
```
Reports: `results/report_*.json` and `results/experiments_*.json`, aggregate only. Per-query details stay in
`evaluation/private/` (git-ignored). Twin uses the stored vector of the reference place, so it makes no model call.
Discover and Twin apply the record's state constraint as a filter.

### Results (index v20261216T164408Z, 1,260 searchable places; 16 Dec 2026, 22:15 IST)
Decisions were made on **dev splits only**. Validation and test are reported after those decisions. The dev numbers are
tuned and must not be read as the headline.

**Web-sourced set, Param 2 direct cosine (in-corpus records only):**

| split | n | Hit@1 | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|---|
| dev (decisions made here) | 10 | 0.000 | 0.300 | 0.300 | 0.153 |
| validation | 3 | 0.000 | 0.000 | 0.000 | 0.008 |
| **test** | **11** | **0.273** | **0.364** | **0.455** | **0.317** |

By mode, all splits: Recall n=14, Hit@5 0.143, MRR 0.104 · Discover n=6, Hit@5 0.333 · Twin n=4, Hit@1 0.50, Hit@5 0.75.
The keyword baseline scores 0, because most queries are in Hindi or Marathi and all documents are in English.

**Seed set (team-written), Param 2:** dev n=13 Hit@5 0.769, MRR 0.493 · **test n=17 Hit@5 0.294, MRR 0.184**.

**Honest reading:** on realistic web-derived memories, the exact place is in the top 5 for about one query in seven
(Recall). Twin and Discover do better. Half of the remembered places are not in the dataset at all, so coverage, not
ranking, is the main limit.

#### Experiments (dev only; the raw `results/experiments_dev_*.json` files were removed on 17 Dec and remain in git history)
| Variant | seed dev MRR | web dev MRR | Decision |
|---|---|---|---|
| A baseline text | 0.430 | 0.032 | — |
| B improved text, **no** OSM sentence | 0.427 | 0.049 | **adopted** (≥ C on both; OSM refreshes no longer force re-embedding) |
| C improved text + OSM sentence | 0.422 | 0.041 | ablation |
| D1 drop approximate position without Wikidata identity | 0.487 | 0.057 | **adopted** (2 web-dev targets become unsearchable) |
| D2 drop no-Wikidata/Wikipedia and short texts | 0.451 | 0.016 | rejected |
| D3 = D1 + D2 | 0.497 | 0.030 | rejected (loses 4 web-dev targets) |
| K Kind = places + towns | 0.423 | 0.068 | **adopted as a visible default filter** (no target lost) |

#### Recall pool size (simulated truthful strict answers; clearly labelled)
Target inclusion in the pool (dev splits): web 0.25 / 0.50 / 0.88, seed 0.92 / 0.92 / 1.00 for pools of 50 / 100 / 200, so
the **default is 200**. Strict answers rarely shrink the pool: verified "No" facts are sparse because they are conservative,
so refinement mostly shows evidence rather than eliminating candidates.

#### No-match calibration
Not calibrated: the dev splits have too few correct top-1 in-corpus queries (seed 3, web 0; at least 5 are needed). The UI
therefore says **"Possible candidates. We cannot reliably identify the exact place from the available evidence."** It never
claims a strong match. FAR/FRR are not reported because no threshold was frozen.

**Older raw reports.** Reports from index versions before `v20261217T063519Z` (16 Dec runs, the first 17 Dec seed runs) and the
dev-experiment JSONs were removed from the working tree on 17 Dec to keep the repository small. The numbers quoted from them
in the docs (for example the seed Hit@1 0.500 → 0.433 change) can be checked in the git history before the cleanup commit.

---

# Appendix D: Every model call

*Verbatim from `docs/model_calls.md`.*

**The only model Pata uses is BharatGen Param 2 Embedding** (`param2-embedding`). Every call goes through one adapter,
`backend/app/services/param2.py` → `Param2Client`. No other module talks to a model. Check:
`grep -rnE "openai|anthropic|gemini|transformers|sentence_transformers|/embeddings" backend scripts frontend/src`
(the only hit for `/embeddings` is the adapter).

### API contract (documented by BharatGen and verified on the endpoint: `docs/param2_capability_evaluation.md`)
- `POST {PARAM2_API_BASE_URL}/embeddings`, `Authorization: Bearer <key>`, body `{"model": "param2-embedding", "input": [str], "instruction"?: str, "dimensions"?: int}`.
  The adapter refuses any other request field.
- Response `data[].embedding`: **2048 floats, L2-normalised**. Pata re-normalises anyway and rejects wrong dimensions.
  `usage.prompt_tokens` and `usage.cost` (0.0001 per token) are reported per request.
- **Queries** are sent with the documented retrieval instruction `Retrieve text based on user query.` (adds 7 tokens);
  **documents** are sent without one, as the model card specifies. Adopted after a dev experiment and confirmed on held-out.
- Input limit **2048 tokens**; longer input is silently truncated by the endpoint, so Recall refuses inputs that reach it.
- Batches of 16 work (`PARAM2_BATCH_SIZE`). Rate limit and quota were not documented. The key is "limited usage".

### Call sites (complete list)
| # | `purpose` logged | File → function | When | Input text | Output | Used for |
|---|---|---|---|---|---|---|
| 1 | `index_documents` | `scripts/build_index.py` → `main()` → `Param2Client.embed_documents` | offline, only for records whose embedded text changed (content-hash cache) | source-ordered whole-place description, ≤ ~1,024 tokens (≈3.4k chars), no prices/hours/phones/URLs | 2048-d vector per place, stored in `data/index/v*/vectors.npy` | the semantic index |
| 2 | `query_discover` | `backend/app/main.py` → `discover()` → `embed_query` | each Discover search | the user's query text, unchanged, + documented query instruction | 1 vector, in memory only | cosine against eligible places |
| 3 | `query_recall` | `backend/app/main.py` → `recall()` → `embed_query_checked` | each **new** Recall search (refinement reuses the in-memory vector, so no call) | the user's memory text (≤ 5,000 chars), unchanged, + documented query instruction; refused if the API reports the 2048-token cap | 1 vector, kept in RAM for 30 min with the session | cosine; refinement only filters |
| 4 | `evaluation_query` | `scripts/evaluate.py` → `main()` → `embed_query` | evaluation runs only | labelled evaluation query (seed set or web-sourced paraphrase) | 1 vector, cached in `evaluation/private/query_vectors.sqlite` (git-ignored) | metrics |
| 5 | `evaluation_ablation_documents` | `scripts/evaluate.py --ablation`, `scripts/experiments.py`, `scripts/text_experiments.py` → `embed_documents` | evaluation only | ablation variants of place texts | vectors in the document cache | text ablations |
| 6 | `experiment_*` | `scripts/experiments/*.py` (probe, instruction, context length, needle, description pilot, long memory, tokenizer ratio) | capability experiments only | labelled evaluation queries, real place texts, and clearly synthetic test sentences | vectors in caches / result JSON | `docs/param2_capability_evaluation.md` |

**No model call** happens for Place Twin or compare (both use stored document vectors), refinement, question selection,
place-name detection, filters, map-area search, distances, maps, photos, evidence, name lookup, feedback or the start-screen browse list.
GPS coordinates never reach the model.

### Totals (from the `model_calls` table, 17 Dec 2026, 02:40 IST)
| purpose | calls | texts | prompt tokens |
|---|---|---|---|
| index_documents | 216 | 3434 | 638,016 |
| experiment_description_pilot | 15 | 198 | 132,136 |
| experiment_long_memory | 188 | 188 | 97,212 |
| experiment_needle_docs | 16 | 64 | 53,812 |
| evaluation_ablation_documents | 8 | 102 | 31,342 |
| experiment_context_length | 14 | 14 | 16,140 |
| experiment_query_instruction | 121 | 121 | 4,910 |
| evaluation_query | 107 | 107 | 3,422 |
| experiment_tokenizer_ratio | 4 | 4 | 2,828 |
| query_recall | 35 (1 not ok) | 35 | 777 |
| experiment_needle_query | 20 | 20 | 544 |
| experiment_instruction_latency | 20 | 20 | 544 |
| query_discover | 22 | 22 | 441 |
| experiment_param2_probe | 3 | 6 | 92 |
| **total** | **789** | | **982,216** |

Not in the table: the two pre-start contract-check requests at 16:57 IST (see `organizer_questions.md` Q1).
Live summary: `GET /api/audit/model-calls`. Current totals (17 Dec, ~13:45 IST): about 1,000 calls, 2.30M tokens (see DRISHTI_COMPLETE_GUIDE.md §4.8).

### Compliance timeline
- Official start: 16 Dec 2026, 18:00 IST. First logged Param 2 call: 18:17 IST. First public-data download: 18:00:27 IST.
- Pre-start activity (code, plus a two-request API smoke test) is disclosed in `docs/organizer_questions.md` Q1. Git history is unmodified.
- API access ends 17 Dec 2026, 18:00 IST. After that, new searches fail with an explicit message, as described below.

### Quota practice
- Estimate before spending: `build_index.py --dry-run` prints how many texts need embedding and how many are cached.
- A content-hash cache (`data/cache/embeddings.sqlite`) prevents re-embedding unchanged text. Rebuilding with a different
  text variant that was already embedded costs zero tokens.
- The OSM sentence was removed from embedded text (decision on dev splits), so OSM refreshes no longer trigger re-embedding.
- When the key's quota is exhausted, the provider returns an error. Pata reports "Param 2 unavailable (key rejected or
  quota exhausted)" and **does not** switch models. The key lives only in the server-side `.env`, which the user updates.

### Logging
Each call writes `ts, purpose, text_count, prompt_tokens, latency_ms, status, error` to `model_calls`.
**Raw text is never logged.** The server log has no query text either (uvicorn access logs show paths only; queries are POST bodies).

### Failure behaviour
Missing key → `503 param2_unavailable`. 401/403 → "key rejected (expired or invalid)". 429/5xx → bounded retries with
`Retry-After`, then 503. **There is no fallback model.**

---

# Appendix E: Limitations, decisions and trade-offs

*Verbatim from `docs/limitations.md`.*

Status of the 25 Pata v3 limitations in this build. "Done" means the mitigation is implemented in code, **not** that the
limitation is solved. Measured numbers live in `evaluation/results/` and `data/processed/audit_report.json`.

| # | Limitation | What this build does | Status | Remaining caveat |
|---|---|---|---|---|
| 1 | Forgotten-place search is occasional | Discover is the default tab; Place Twin is a separate tab | Done | Demand not validated with users |
| 2 | Small regional coverage | 8 states chosen by Wikivoyage data availability; rich vs basic tiers; actual counts on About page; out-of-corpus → no-match state (after calibration) | Partial | No national rich coverage. Basic tier is small (no broad OSM layer yet) |
| 3 | Famous sites only | Wikivoyage See/Do listings include many smaller places | Partial | Local dhabas, markets and cafes not ingested (P1) |
| 4 | Twin ignores travel factors | Confirmed origin, radius, category and state filters; straight-line distance labelled; directions link; explicit "no cost/crowd/climate claims" note | Done (P0) | No fees, seasons or amenities (P1). No road distance |
| 5 | Long articles favour famous places | One whole-place text per place, fixed field order, per-field caps (listing 600, lead 600, Understand 500, Wikipedia 450/700 chars, ≤5 nearby features) | Done | Caps are engineering choices, not tuned |
| 6 | Regional-language Wikipedia sparse | English corpus + Param 2 cross-lingual retrieval; Wikidata/OSM multilingual names for lookup; UI in EN/HI/MR | Done | Cross-lingual quality per language must be measured |
| 7 | Memories mention feelings | Wikivoyage experiential text is the primary source; nothing is inferred from geometry | Partial | Community descriptions are P2 |
| 8 | Local nicknames missing | Wikidata labels/aliases in 16 languages; OSM `name:*`, `alt_name`, `loc_name`, `old_name` when matched by QID or same name within 200 m | Done | OSM matching is conservative; moderated aliases are P2 |
| 9 | Missing/restricted photos | Commons license check (CC0/PD/CC BY/BY-SA only), author + license shown, neutral placeholder | Done | Many places have no photo |
| 10 | Roman Hindi/Hinglish unknown | Original text is sent unchanged; measured as its own language group in evaluation | Partial | No normalization dictionary. The web-sourced set has **no** Hinglish records (none found), so Hinglish quality is measured only on 4 team-written seed queries |
| 11 | Negation and numbers weak | Strict constraints are explicit controls (radius, type, Kind, state, map area, Yes/No clues). Free text is never parsed into hard filters: "no waterfall nearby" cannot become waterfall = yes. Place names in the text produce only a *suggestion* ("Search near X?") that applies after a click | Partial | Negation inside the text still influences the embedding |
| 12 | Similarity-based tags give false yes | Attributes are three-state, from source category or OSM geometry only, each with method + evidence; never from cosine | Done | Category keyword rules can still misclassify (see audit sample) |
| 13 | Wrong memory suppresses true place | Recall searches all indexed regions by default; remembered region is only a view; "sure" can be switched back; non-strict answers never remove anything | Done | — |
| 14 | No-match threshold fragile | No threshold is used until calibration on dev is reliable. Status: **not calibrated** (dev has 3 seed and 0 web correct top-1 queries). UI says "Possible candidates. We cannot reliably identify the exact place from the available evidence." | Mechanism done | Needs more in-corpus dev queries |
| 15 | One lucky sentence dominates | Ranking uses only the whole-place embedding; excerpts shown separately | Done | — |
| 16 | Team queries echo sources | Web-sourced set (58 assistant paraphrases of public posts, names masked, leakage-checked: max 6-gram containment 0.22) kept separate from the team seed set | Partial | Paraphrases are model-written, not first-hand; labels provisional; no volunteers |
| 17 | Techfest visitor bias | Report actual n and origin; no visitor estimates | Mechanism done | Sample will be small and convenience-based |
| 18 | Small per-language samples | Per-language n always reported next to metrics | Done | Small n is noisy |
| 19 | Refinement simulation only | Simulated refinement clearly labelled; real sessions must be recorded separately | Partial | Real session logging is manual |
| 20 | Manual tagging costly | All tags automatic (category rules + OSM geometry + Wikidata elevation); 20-record audit sample generated | Done | Audit must be read by a human |
| 21 | API stops after deadline | Explicit unavailable state. Browsing, lookup, filters and Place Twin (stored vectors) still work | Partial | New searches cannot work without Param 2. Keeping vectors after the window depends on organizer rules |
| 22 | Ambiguous ranking rules | Safe baseline only (filters → direct cosine); questions drafted in `organizer_questions.md` | Done | Waiting for answers |
| 23 | Source rate limits | Sequential requests, per-host intervals, Retry-After, exponential backoff, raw response cache, failed queue, grid-bounded Overpass | Done | Overpass can still be slow |
| 24 | User memory sent to API | Disclosure must be acknowledged before the first search; query text not logged or persisted; GPS never sent to the model | Done | Provider retention policy unknown |
| 25 | Confirmation poisons index | Feedback stored anonymously (mode, place, verdict) and never written to the index | Done | Moderation pipeline is P2 |

### Decisions
- **Text representation:** the embedded text is the standardized whole-place description **without** the OSM "Nearby on the map" sentence (variant B ≥ C on both dev splits). OSM still drives facts, the nearby list and aliases.
- **Eligibility rule D1:** records positioned only at a town centre that also lack Wikidata identity are browse-only (164 records). Chosen on dev splits: MRR rose on both, and 2 web-dev targets became unsearchable. Test was reported afterwards and did not get worse.
- **Kind filter:** visible, defaulting to places + towns. On web dev it raised MRR (0.041 → 0.068) without losing a target. "All, including activities" is one click away.
- **Recall pool = 200**, chosen on dev target inclusion. Refinement filters only and never re-scores.
- **Hub records:** generic short listings ("Pine forest", "Gates", "Pillar Rocks") still appear across unrelated queries. D1 removed the approximate ones; the remaining ones have exact coordinates and are kept (no blacklist).
- **Place Twin uses stored document vectors** (no query-mode re-embedding), because the API exposes no separate task mode. If organizers say otherwise, switch to re-embedding the stored text.
- **Question order** uses the spec's coverage-weighted balance formula, which is deterministic and not a model. Questions are only shown when at least one current candidate has a verified "yes".
- **"No" is only asserted from a determined category** (e.g. a fort is "not a place of worship"). Geographic attributes are yes-or-unknown, because missing OSM data is not evidence of absence.
- Ports: the API runs on 8765 because 8000 was already taken on the dev machine.

### Cut or deferred (and why)
- Place DNA multi-aspect, aspect embeddings: P1; needs quota and organizer approval for aggregation.
- Broad 5k–20k basic OSM layer: deferred to protect the P0 critical path.
- Hinglish normalization, negative clues, numeric ranges, saved places, EXIF: P1.

### Dataset and model performance
See the README "Current status" section. All numbers come from real runs. Additional decisions made on real data:
- **Thin-record threshold (160 chars of source text):** short generic listings ("Pine forest", "Island Walk") outranked real targets
  across languages (hubness). On the dev split (n=13), Hit@5 went from 0.46 to 0.77 with no dev target excluded. Caveat: the seed
  targets skew towards famous, well-described places, so this threshold may under-serve small local places (limitation 3).
- **Approximate placement:** 315 listings without coordinates are placed at their destination's centre. This is done only
  when ≥90% of that page's coordinated listings lie within 15 km. They are clearly flagged, have no directions link and get no OSM facts.
- **OSM via Overpass** was unreliable on 16 Dec (both public servers at capacity). Fallback: run multiple slow passes with
  a lighter, cell-clipped query. Geofabrik's full India extract downloaded at <170 KB/s, so it was not viable.
- **Coverage gaps found by the seed set:** Ajanta, Haji Ali, Murud-Janjira, Shaniwar Wada, Sinhagad, Jog Falls, Hampi's Vittala Temple,
  Key Monastery, Fort Aguada, Gommateshwara and Valley of Flowers are not indexed. They are kept as *covered-state, not-indexed* no-match tests
  rather than added by hand, so coverage is not tuned to the test set.

---

# Appendix F: Data and software licences

*Verbatim from `docs/licenses.md`.*

| Source | What Pata stores | License | Obligation and how Pata meets it |
|---|---|---|---|
| Wikivoyage (en) | Listing text, destination lead/Understand excerpts, coordinates | CC BY-SA 4.0 | Every excerpt links to the exact page revision (`oldid`) with "Wikivoyage contributors". Redistributed derived text stays CC BY-SA. |
| Wikipedia (en) | Introduction excerpts (capped) | CC BY-SA 4.0 | Revision link + "Wikipedia contributors". |
| Wikidata | QIDs, class, coordinates, multilingual labels/aliases, elevation, image filename | CC0 1.0 | No obligation. Credited anyway. |
| OpenStreetMap | Named nearby features (type, name, osm id) and computed distances | ODbL 1.0 | "© OpenStreetMap contributors" shown on the map and pages. The SQLite file contains a derived database: if distributed, it must be offered under ODbL (see note). |
| Wikimedia Commons | Thumbnail URL, file page, author, license | Per file | Shown only if the license is CC0, PD or CC BY / BY-SA. Author and license shown with the photo. Unknown licenses are rejected. |
| OSM tiles | Map display only | OSMF tile usage policy | Attribution shown. No bulk download. Low-traffic demo only. |

**Note on ODbL:** `data/pata.sqlite` mixes CC BY-SA text with ODbL-derived facts. We do not commit it to the public repo. Anyone can rebuild it with `scripts/run_pipeline.sh`. If we publish it, we will publish it under ODbL with share-alike notice for the text excerpts. *This is our reading of the licenses, not legal advice.*

Software: FastAPI, Pydantic, httpx, NumPy, mwparserfromhell, python-dotenv, uvicorn (Python); React, Vite, TypeScript, Leaflet, react-leaflet (JS). All open source.

---

# Appendix G: Data sources

*Verbatim from `docs/data_sources.md`.*

All data is public and openly licensed. Every raw response is cached with its retrieval time in `data/raw/<source>/`
(git-ignored) and is fetched politely: sequential requests, a User-Agent with an optional contact, Retry-After, backoff
and a failed-request queue. **All fetching started after 18:00 IST on 16 Dec 2026** (earliest `retrieved_at` 18:00:27 IST).

| Source | What we take | License / attribution | How it is used | Code |
|---|---|---|---|---|
| **Wikivoyage** (en) | Destination pages for 8 states (40 longest per state), their lead, "Understand" section and See/Do listings, pinned to a revision | CC BY-SA 4.0, "Wikivoyage contributors", revision link per excerpt | Main experiential text; listings become places | `scripts/ingest/wikivoyage.py` |
| **Wikidata** | Entities for destinations and listings (labels/aliases in 16 languages, P31 class, P625 coords, P2044 elevation, sitelinks). **Expansion:** SPARQL by state (P131*) × category group (worship, forts/palaces, caves, water, nature, heritage incl. ASI monuments), only items with coordinates and an English Wikipedia article, ranked by sitelinks | CC0 | Identity, coordinates, multilingual names, category | `scripts/ingest/wikidata.py`, `wikidata_expand.py` |
| **Wikipedia** (en) | Lead paragraph (intro extract) of linked articles, with revision | CC BY-SA 4.0 | Adds description text for places with thin Wikivoyage text | `scripts/ingest/wikipedia.py` |
| **OpenStreetMap** via Overpass | Named features in 0.1° cells around each place: water, waterfalls, peaks, forts, worship, beaches, caves, museums, coastline… | ODbL 1.0, © OpenStreetMap contributors | Three-state facts by straight-line distance, "Mapped nearby" list, multilingual aliases (QID or same name within 200 m). **Not** in the embedded text | `scripts/ingest/osm.py` (`--build-from-cache`) |
| **Wikimedia Commons** | One photo per place, only CC0 / PD / CC BY / CC BY-SA, with author and license | Per file | Display only | `scripts/ingest/commons.py` |

### Current counts (16 Dec 2026, 22:30 IST; `data/processed/audit_report.json`)
- 2,091 places: **1,260 searchable** + 831 browse-only. Of the browse-only, 667 have under 160 chars of source text and 164
  fall under rule D1 (approximate position with no Wikidata identity).
- Searchable by state: Maharashtra 263, Kerala 212, Karnataka 203, Tamil Nadu 163, Rajasthan 145, Himachal 114, Uttarakhand 110, Goa 50.
- Coordinates: 1,423 Wikivoyage, 353 Wikidata, 315 approximate (town centre). Approximate places get no directions link,
  no OSM facts, and a dashed uncertainty circle on the map.
- 757 places with a licensed photo. 6,158 non-English aliases. OSM: 31,125 features from 325 of 461 cells (133 pending,
  3 failed). The Overpass servers were overloaded, so collection continues in background passes.
- Verified facts (yes / no): worship 435/300, lake 532/–, forest 631/–, hills 327/–, sea 307/–, river 285/–, fort 120/124,
  museum 108/740, waterfall 67/–, cave 30/392. A "–" means geography can only be yes or unknown, because missing OSM data
  is not evidence of absence.

### Coverage expansion (in progress)
`wikidata_expand.py discover → select (≤40 per group, ≤150 per state, existing QIDs excluded) → entities → wikipedia → commons`,
then `build_places.py` and `build_index.py`. Selection is systematic, by state × category × sitelinks. **Places missing from
the evaluation sets are diagnostics: they are never added one by one.** Some Wikidata SPARQL groups time out on the public
endpoint. The script retries those one class at a time and records any group that still fails.

### What is not used
No scraped reviews, no Google data, no proprietary maps, no machine translation, and no Reddit or other forum text in the
product. Forum posts appear only as short assistant paraphrases in the evaluation set, with URLs (`evaluation/source_manifest.csv`).

---

# Appendix H: Offline mode and API expiry

*Verbatim from `docs/offline_mode.md`.*

Competition API access ends **17 Dec 2026, 18:00 IST**. What keeps working depends on organizer answers
(`organizer_questions.md` Q2–Q4).

| Feature | Needs Param 2 at request time? | After expiry |
|---|---|---|
| Discover, Recall (new search) | **Yes**: the query must be embedded | Explicit "Param 2 unavailable" message. No fallback model |
| Recall refinement within a live session | No (vector kept in memory 30 min) | Works until the session expires |
| Place Twin, compare | No (stored document vectors) | Works **if** keeping vectors is allowed (Q2, Q3). Otherwise turn it off with `PATA_FEATURE_TWIN=0` |
| Browse, name lookup, place details, evidence, facts, map, filters | No | Works |
| Evaluation re-runs | Only for uncached queries | Cached query vectors (`evaluation/private/`) reproduce the reported numbers if retention is allowed |

### Running without a key
Leave `PARAM2_API_KEY` empty. `/api/health` reports `param2.configured=false`, and the UI shows a banner saying new
semantic searches cannot run. Nothing silently degrades into keyword search.

### If vectors must be deleted
```bash
rm -rf data/index/v* data/index/CURRENT data/cache/embeddings.sqlite evaluation/private/query_vectors.sqlite
```
The app then serves browsing and lookup only. With a valid key, `build_index.py` rebuilds the index (cost estimate first:
`--dry-run`).

### Demo without live API
A recorded walkthrough (GIF/screens) is the fallback for judges if no key is available. It was recorded against the live API
before expiry and is labelled with its date.

---

# Appendix I: Architecture diagram

*Verbatim from `docs/architecture.md`.*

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

### Production ranking pipeline (unchanged, by design)
`user-confirmed eligibility filters → Param 2 embeddings → direct cosine similarity → stable ID tie-break`
(`backend/app/services/retrieval.py`). There is no second ranking stage: no BM25 fusion, CSLS, mean-centering, hubness
correction or weighted fusion. Every quality improvement acts on the **data**, through the text representation and
eligibility rules, or on **filters the user sees and controls**.

### Components
| Layer | Files | Notes |
|---|---|---|
| Model adapter | `backend/app/services/param2.py` | Only path to a model. Batching, retries, dimension check, call log without text |
| Index | `backend/app/services/retrieval.py` | NumPy matrix (`vectors.npy`) + `ids.json` + manifest with per-record text hashes. Records whose DB text hash differs from the manifest are **dropped at load** (stale vectors are never served). The `CURRENT` pointer is switched by atomic rename after the build validates |
| Filters | `Filters`: origin+radius (haversine), categories, states, kinds, bbox, exclude ids | Masks only, never weights |
| Recall | `main.py::_recall_view`, `services/refinement.py`, `services/sessions.py` | Pool of 200 (chosen on dev). Unknowns are never removed. Region "sure/unsure" is a view, not a hidden filter |
| Facts | `services/taxonomy.py`, `scripts/build_places.py::attributes_for` | Yes from category or OSM geometry within a distance. No only from conservative category exclusions. Missing data = unknown |
| Location detection | `services/locations.py` | Dictionary of the 8 state names (EN/HI/MR/TA) plus indexed town names and aliases. Uncertainty words → "uncertain". Suggestion only |
| Feature switches | `config.FEATURES` | `PATA_FEATURE_TWIN`, `PATA_FEATURE_REFINEMENT`, `PATA_FEATURE_LOCATION_DETECTION` |
| Frontend | `frontend/src` (React 19 + Vite + Leaflet) | Discover / Recall / Place Twin / About. EN/HI/MR UI strings written by hand |

### Data model (SQLite `data/pata.sqlite`)
`places` (id, name, category, state, destination, lat/lon, coord_source, wikidata_id, osm_id, coverage_tier, embed_text +hash,
record_kind, eligibility_note) · `aliases` (multilingual names) · `sources` (url, revision, license, excerpt) ·
`attributes` (key, value 1/0/NULL, method, evidence) · `landmarks` (OSM features + straight-line distance) · `images`
(Commons, license-checked) · `model_calls` · `feedback` (mode, place, verdict; anonymous) · `ablation_texts`.

### Privacy boundaries
Query text exists only in the request, the Param 2 call and process memory. It is not written to the DB or logs
(`--no-access-log`). Recall sessions keep the **vector**, not the text, for 30 minutes. GPS stays server-side for the
distance mask. Map tiles and Commons images load straight from OSM and Wikimedia servers, which can see the user's IP;
the privacy notice says so.

---

# Appendix J: Mumbai showcase examples (real API outputs)

*Verbatim from `docs/demo_examples_mumbai.md`.*

Run 17 Dec 2026 13:42 IST against `http://127.0.0.1:8765`, scope **Mumbai pilot** (Greater Mumbai boundary as an eligibility filter, then direct cosine). Results are exactly what the API returned; nothing is pinned or hard-coded. These are **showcase examples, not an evaluation** (the diagnostic benchmark is `evaluation/mumbai/`). Queries were written by the team (constructed).

Index `v20261217T080943Z`, 2179 vectors.

### Discover · en

> A seaside promenade for an evening walk where people sit on the sea wall and watch the sunset

1. Bandstand Promenade (activity, Mumbai › Western Suburbs)
2. Coastal Road Promenade (activity, Mumbai › North Central)
3. Carter Road Promenade (activity, Mumbai › Western Suburbs)
4. Marine Drive (activity, Mumbai › South)
5. Juhu Beach (beach, Mumbai › Western Suburbs)

### Discover · hi

> शाम को समुद्र किनारे टहलने की जगह, जहाँ लोग दीवार पर बैठकर सूरज डूबता देखते हैं

1. Bandstand Promenade (activity, Mumbai › Western Suburbs)
2. Juhu Beach (beach, Mumbai › Western Suburbs)
3. Marvé Beach (beach, Mumbai › North)
4. Girgaon Chowpatty (beach, Mumbai › South)
5. Manori Beach (beach, Mumbai › North)

### Recall · en

> A white mosque out in the sea that you reach by walking along a narrow causeway; at high tide the path goes under water

Param 2 input: 36 tokens of 2048.

1. Haji Ali Dargah (dargah, Mumbai › South Central)
2. Jama Masjid (mosque, Mumbai › South Central)
3. Bandstand Promenade (activity, Mumbai › Western Suburbs)
4. Gorai Beach (beach, Mumbai › North)
5. Marvé Beach (beach, Mumbai › North)

Refinement question: *Was it in or next to a forest or wildlife area?* → answered **yes** (unknowns are never removed). Candidates: 185 → 185. Top 3 now: Haji Ali Dargah (dargah, Mumbai › South Central); Jama Masjid (mosque, Mumbai › South Central); Bandstand Promenade (activity, Mumbai › Western Suburbs)

### Recall · mr

> समुद्रात एक दर्गा होता, तिथे जायला अरुंद रस्ता होता आणि भरतीच्या वेळी तो पाण्याखाली जातो

Param 2 input: 33 tokens of 2048.

1. Haji Ali Dargah (dargah, Mumbai › South Central)
2. Ferry Wharf (attraction, Mumbai › South Central)
3. Marvé Beach (beach, Mumbai › North)
4. Gorai Beach (beach, Mumbai › North)
5. Breach Candy (attraction, Mumbai › South)

Refinement question: *Was it in or next to a forest or wildlife area?* → answered **yes** (unknowns are never removed). Candidates: 185 → 185. Top 3 now: Haji Ali Dargah (dargah, Mumbai › South Central); Ferry Wharf (attraction, Mumbai › South Central); Marvé Beach (beach, Mumbai › North)

### Recall · hinglish

> jungle ke beech pahadi pe purani Buddh gufaayein thi, pathar kaat ke banaye kamre aur ek bada hall

Param 2 input: 47 tokens of 2048.

1. Kanheri Caves (cave site, Sanjay Gandhi National Park)
2. Mandapeshwar Caves (cave site, Mumbai › North)
3. Mahakali Caves (cave site, Mumbai › Western Suburbs)
4. Chaitya Bhoomi (attraction, Mumbai › North Central)
5. Global Vipassana Pagoda (attraction, Mumbai › North)

Refinement question: *Was it in or next to a forest or wildlife area?* → answered **yes** (unknowns are never removed). Candidates: 185 → 185. Top 3 now: Kanheri Caves (cave site, Sanjay Gandhi National Park); Mandapeshwar Caves (cave site, Mumbai › North); Mahakali Caves (cave site, Mumbai › Western Suburbs)

### Discover · en

> Heritage buildings with Gothic architecture, stone arches and a clock tower

1. Victorian Gothic and Art Deco Ensembles of Mumbai (attraction, Mumbai › Fort)
2. Rajabai Clock Tower (monument, Mumbai › Fort)
3. Gloria Church (church, Mumbai › South Central)
4. Maneckji Seth Agiary (temple, Mumbai › Fort)
5. Tower of Silence (monument, Mumbai › South)

### Discover · mr

> गॉथिक शैलीतील जुन्या दगडी इमारती आणि घड्याळाचा मनोरा

1. Victorian Gothic and Art Deco Ensembles of Mumbai (attraction, Mumbai › Fort)
2. Rajabai Clock Tower (monument, Mumbai › Fort)
3. Mumbai/Fort (travel destination, Mumbai › Fort)
4. Gloria Church (church, Mumbai › South Central)
5. Maneckji Seth Agiary (temple, Mumbai › Fort)

### Recall · en

> When I was about ten, my uncle took us on a long local train ride to the north of the city. We got off and walked for a long time through a forest; there were monkeys everywhere and it was very hot. > > At the top of a hill there were many caves cut into the black rock. One was a huge hall with pillars and a round dome-like shape at the end, and there were small rooms where, my uncle said, monks used to live and study. > > I remember water tanks cut into the rock and steps everywhere. I don't remember the name at all.

Param 2 input: 144 tokens of 2048.

1. Kanheri Caves (cave site, Sanjay Gandhi National Park)
2. Mahakali Caves (cave site, Mumbai › Western Suburbs)
3. Mandapeshwar Caves (cave site, Mumbai › North)
4. North Mumbai (travel destination, Mumbai › North)
5. Colaba Woods (park or garden, Mumbai › South)

Refinement question: *Was it in or next to a forest or wildlife area?* → answered **yes** (unknowns are never removed). Candidates: 185 → 185. Top 3 now: Kanheri Caves (cave site, Sanjay Gandhi National Park); Mahakali Caves (cave site, Mumbai › Western Suburbs); Mandapeshwar Caves (cave site, Mumbai › North)

### Place Twin · places like Juhu Beach

(stored Param 2 vector of the reference place; no new model call)

1. Juhu (attraction, Chhatrapati Shivaji Maharaj International Airport)
2. Girgaon Chowpatty (beach, Mumbai › South)
3. Marvé Beach (beach, Mumbai › North)
4. Manori Beach (beach, Mumbai › North)
5. Ferry Wharf (attraction, Mumbai › South Central)
