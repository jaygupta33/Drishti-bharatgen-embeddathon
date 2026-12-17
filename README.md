# Drishti (दृष्टि): describe a place in your own language and find where it is

| | |
|---|---|
| **Project name** | Drishti (दृष्टि, "sight" or "vision") |
| **Live demo** | **[http://drishti.3.26.159.123.nip.io](http://drishti.3.26.159.123.nip.io)** (same site: [http://3.26.159.123](http://3.26.159.123)) |
| **GitHub** | [github.com/jaygupta33/drishti-bharatgen-embeddathon](https://github.com/jaygupta33/drishti-bharatgen-embeddathon) |
| **Languages tested on** | **All 22** scheduled languages of India, plus English ([results](evaluation/languages22/README.md)) |
| **AI model** | **BharatGen Param 2 Embedding only.** No LLM, translation, speech, vision or re-ranking model ([every call](docs/model_calls.md)) |
| **Hackathon** | BharatGen Embeddathon 2026 (Techfest 2026–27, IIT Bombay) |

All documentation in one file: [`DRISHTI.md`](DRISHTI.md). Evaluation: [`evaluation/`](evaluation/README.md).

---

## 1. The problem (use case)

Most map and travel search in India expects you to **already know the exact name of a place, spelled in English**. That
is not how people remember or ask about places:

- *"बचपन में एक मंदिर गया था जो पहाड़ के ऊपर था और नीचे एक बड़ी झील थी"* (as a child I visited a temple on top of a hill with
  a big lake below). They remember the experience, not the name.
- *"मुंबई में समुद्र किनारे वाली मशहूर जगह जहाँ खाने के ठेले होते हैं"* (a famous seaside place in Mumbai with food stalls).
  The answer is Juhu Beach, but the person doesn't type "Juhu Beach".
- Someone who speaks Tamil, Bengali or Odia at home and finds it easier to describe a place in that language than in English.

A keyword search fails all three: the words in the question are not the words in the place's description, and often not
even in the same script. **Drishti lets people across India describe a place in their own language, the way they
experienced it, and shows the matching places on a map**, with the source text and a photo so they can check it is the
right one. It also works the other way round: **mention a place you visited and Drishti finds where it is.**

**Example (live site, Mumbai):** "a popular beach with many food stalls" → 1. Juhu Beach, 2. Marvé Beach, 3. Girgaon
Chowpatty. The same sentence found Juhu Beach first in Hindi, Marathi, Tamil and 14 other languages (17 of 22 tested).

## 2. What it does

Drishti turns every place's description, and your words, into Param 2 embeddings, then ranks places by how close their
meaning is (cosine similarity), after the filters you choose (region, distance, type). Three ways to search:
**Discover** (describe what you want: "a quiet waterfall with trekking near Mumbai"), **Recall** (describe a place you
visited and answer yes / no / don't-remember questions to narrow it down) and **Place Twin** ("somewhere like Manali,
within 300 km").

## 3. Who it's for

- **People who don't search in English**: the many Indians who are more comfortable in Hindi, Marathi, Tamil, Bengali,
  Telugu or another Indian language, including mixed language such as Hinglish.
- **People who remember an experience but not a name**: someone trying to find a temple, fort or beach they visited years
  ago, or a place a relative described.
- **Travellers and locals planning an outing** who know the kind of place they want ("a sea fort we can walk to at low
  tide") but not where it is.
- **Older users and first-time internet users**, for whom spelling an exact English name is the hardest part of search.

## 4. Our aim, and why we are not there yet

**Our main aim is for people to find everyday, local places and experiences in their own town, in their own language**,
not only well-known travel destinations: the small temple by the lake, the chai stall near the station, the ghat where
people gather in the evening, the park, the weekly market, the old library. Search should work for *"मेरे मोहल्ले में शाम
को बैठने वाली शांत जगह"* (a quiet place to sit in the evening in my neighbourhood) as well as for the Gateway of India.

**What stops us today is data, not the model.** Detailed information about small local places is held in commercial map
and places databases such as the Google Places API. These are **charged per request**, and their terms limit storing and
re-using their content, which an embedding index needs to do. Within a hackathon we could only use **open, freely
licensed data** (Wikipedia, Wikivoyage, Wikidata, OpenStreetMap, Wikimedia Commons; section 8). Open data describes
well-known places well but has little or no text for most neighbourhood places. So today Drishti covers 2,179 searchable
places in 8 states, with a deeper Mumbai pilot (185 places), and **most local places in a town are not in the data yet**.

Our evaluation (section 9) shows the rest of the system works: the data is indexed accurately, Param 2 finds the right
place across all 22 languages, and when a search fails, the most common reason is that the place is not in the data.

## 5. Future plans and vision

**The vision: Param 2 embeddings inside India's large maps and places platforms.** The search engine is ready; what it
needs is data. Integrated with a places platform such as the **Google Places API**, which already lists almost every
shop, temple, park and market in India, the same Drishti pipeline (place descriptions → Param 2 → cosine search) would
make *every* local place searchable by description, in all 22 languages, without changing the model or the ranking.

1. **Integrate a large places data source** (for example the Google Places API, under a licence that allows embedding
   its descriptions), so everyday local places, not just famous ones, can be found by description.
2. **Local coverage, town by town**, also through city and state open-data programmes (data.gov.in, heritage lists).
3. **Community descriptions:** residents describe their own local places in their own language (moderated, with
   consent and a clear licence), making them findable by everyone.
4. **All of India:** extend from 8 states and the Mumbai pilot to every state and union territory.
5. **Native-speaker review** of the interface and test queries in all 22 languages (today 3 languages have the full
   interface and 16 the core screens).
6. **Road distance and travel time** with an open routing engine on OpenStreetMap, plus HTTPS so "use my location"
   works on phones.
7. **Independent evaluation** with real memories collected from users with consent.

## 6. How it works

```
Open data (Wikivoyage, Wikipedia, Wikidata, OpenStreetMap, Commons)
  → fetch (cached, resumable) → normalise → merge and de-duplicate → one description text per place
  → Param 2 Embedding (documents) → versioned NumPy index (2,179 × 2,048)

Your words → Param 2 Embedding (query, with the documented retrieval instruction)
Your filters (region, distance, type) → eligible places
  → cosine similarity → stable ID tie-break → results with source text, licence, photo, map and directions
```

- **Ranking pipeline:** user-confirmed eligibility filters → Param 2 embeddings → direct cosine similarity → stable ID
  tie-break. No keyword fusion, re-ranking or second model. Results are shown as *possible candidates*.
- **Mumbai pilot:** the Greater Mumbai municipal boundary (OpenStreetMap relation 7888990) is a filter applied *before*
  ranking; nothing is added to the query.
- **Stack:** FastAPI + SQLite + NumPy (`backend/app`); React + Vite + TypeScript + Leaflet (`frontend/`).
- **Interface languages:** English, Hindi and Marathi in full; 16 more (Tamil, Telugu, Kannada, Malayalam, Bengali,
  Gujarati, Punjabi, Odia, Assamese, Nepali, Urdu, Sindhi, Konkani, Maithili, Dogri, Sanskrit) with core screens.
  Search itself accepts any language.

## 7. Model calls

**The only model is BharatGen Param 2 Embedding** (`param2-embedding`, 2,048 dimensions), through one adapter:
`backend/app/services/param2.py`. Full list with files and functions: [`docs/model_calls.md`](docs/model_calls.md).

| # | When | What is sent | Result |
|---|---|---|---|
| 1 | Building the index (offline, only for places whose text changed) | Each place's description, up to about 1,024 tokens | One vector per place, stored in `data/index/` |
| 2 | Each Discover search | The user's words, unchanged, with the instruction "Retrieve text based on user query." | One query vector, kept in memory only |
| 3 | Each new Recall search | The user's memory (up to 5,000 characters; refused, never truncated, at the 2,048-token limit) | One query vector, kept 30 minutes for the session |
| 4–6 | Evaluation and capability experiments only | Test queries and place texts | Metrics in `evaluation/` |

**No model call** for Place Twin, refining with questions, filters, maps, distances, photos, name lookup or the start
screen. **GPS never reaches the model.** Search text is never logged. About 1,650 calls and 2.3M tokens in total (local
log, 17 Dec), almost all for building the index and for experiments.

## 8. Places data and sources

| | Count |
|---|---|
| Public places in the database | 3,076 in 8 states |
| **Searchable** (enough text to embed) | **2,179** |
| Browse-only (too little text, or only an approximate position) | 897 |
| Searchable inside Greater Mumbai | 185 |
| Places with a licensed photo | 1,482 |

**Searchable places by state:** Maharashtra 449, Kerala 351, Karnataka 348, Tamil Nadu 306, Rajasthan 259, Uttarakhand
226, Himachal Pradesh 159, Goa 81. **By kind:** places 1,859, towns and destinations 280, activities 27, neighbourhoods 13.

| Source | What we use | Licence | Places |
|---|---|---|---|
| **Wikipedia** (English and Indian-language editions) | Article intros and sections, plus intros in Indian languages, each pinned to a revision | CC BY-SA 4.0 | 1,811 with an intro, 1,736 with article text, 1,016 with an Indian-language intro |
| **Wikivoyage** (English) | Destination pages and their See / Do listings | CC BY-SA 4.0 | 1,635 listings, 282 destination pages |
| **Wikidata** | Identity, coordinates, type, and place names in Indian languages | CC0 | 1,873 |
| **OpenStreetMap** | Coordinates, nearby features (lakes, forts, beaches…), the Mumbai boundary | ODbL 1.0, © OpenStreetMap contributors | 1,916 |
| **Wikimedia Commons** | One photo per place (CC0, public domain, CC BY or CC BY-SA only) | Per file | 1,482 |

**Place names in Indian languages** (Wikidata, used for name lookup): Tamil 1,197 places, Hindi 1,051, Malayalam 791,
Kannada 725, Telugu 711, Bengali 625, Marathi 560, Urdu 512, Punjabi 453, Gujarati 383, Sanskrit 230, Odia 221, Kashmiri
180, Assamese 170, Nepali 163, Maithili 118, Santali 111, Konkani 66, Sindhi 33, Manipuri 14. Bodo and Dogri have none on
Wikidata.

**Not used:** Google Maps or Places data, review sites, scraped forums or any paid source. Every result links to its exact
source revision and licence. Details: [`docs/data_sources.md`](docs/data_sources.md), [`docs/licenses.md`](docs/licenses.md).
These counts come from [`evaluation/index_integrity_results.json`](evaluation/index_integrity_results.json).

## 9. Evaluation and results

Full details, every test query and how to re-run everything: **[`evaluation/README.md`](evaluation/README.md)**.

**How to read the scores.** For each test query we know which place is the right answer, and we look at where it appears
in Drishti's results:

| Score | Meaning | Example: 0.8 means… |
|---|---|---|
| **Hit@1** | The right place is the **first** result | the right place came first for 8 out of 10 queries |
| **Hit@3** | The right place is in the **top 3** | it was in the top 3 for 8 out of 10 queries |
| **Hit@5** | The right place is in the **top 5** | it was in the top 5 for 8 out of 10 queries |
| **Hit@10** | The right place is in the **top 10** | it was in the top 10 for 8 out of 10 queries |
| **MRR** (mean reciprocal rank) | 1 if the right place is 1st, ½ if 2nd, ⅓ if 3rd, and so on, averaged over all queries | the right place is usually first or second |

All scores run from 0 (never found) to 1 (always found). Higher is better.

**a) The data is indexed accurately** ([`evaluation/index_integrity.py`](evaluation/index_integrity.py), no model calls):

| Check | Result |
|---|---|
| Every searchable place has exactly one vector, and no other place has one | 2,179 / 2,179 ✅ |
| The text each vector was made from is the text in the database now | 2,179 / 2,179 ✅ |
| Each vector is byte-for-byte what Param 2 returned for that text | 2,179 / 2,179 ✅ |
| Vectors are 2,048-d, finite and unit length | ✅ |
| Every searchable place has coordinates and a licensed, linked source | ✅ |
| Typing a place's name in an Indian language finds that place first | 30 / 30 in every language with names (Santali 29 / 30, Manipuri 14 / 14) ✅ |

**b) Search finds the right place** (Mumbai pilot, 32 queries in English, Hindi, Marathi and Hinglish):
Hit@1 **0.656**, Hit@5 **0.906**, Hit@10 **0.969**, MRR **0.775**: the right place came first for 21 of 32 queries and
was in the top 10 for 31 of 32.

**c) All 22 languages** (10 Mumbai queries per language, 230 queries):

| | Hit@1 | Hit@3 | MRR |
|---|---|---|---|
| **Param 2 (Drishti)**, average over the 22 languages | **0.51** | **0.78** | **0.66** |
| Keyword search on the same places, average over the 22 languages | 0.09 | – | 0.14 |
| Param 2, English | 0.80 | 1.00 | 0.88 |
| Keyword search, English | 0.90 | – | 0.93 |

Keyword search only works when the query shares words with the English source text, so it fails in almost every Indian
language; Param 2 matches meaning across scripts. Per-language table: [`evaluation/languages22/README.md`](evaluation/languages22/README.md).
Every query with its English meaning, the expected place and the top 3 results:
[`QUERIES_AND_RESULTS.md`](evaluation/languages22/QUERIES_AND_RESULTS.md).

**d) Param 2 against keyword, fuzzy and regex search** (62 multilingual queries, same places and filters; live index
`v20261217T080943Z`, [`baseline_comparison.json`](evaluation/baseline_comparison.json)):

| Method | Hit@1 | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|
| **Param 2 Embedding (Drishti)** | **0.242** | **0.484** | **0.516** | **0.348** |
| BM25 keyword ranking | 0.113 | 0.210 | 0.258 | 0.160 |
| TF-IDF keyword matching | 0.097 | 0.210 | 0.242 | 0.152 |
| Fuzzy character matching | 0.032 | 0.145 | 0.226 | 0.091 |
| Regex name matching | 0.000 | 0.000 | 0.016 | 0.003 |

Param 2 ranks the right place higher than BM25 in 36 of 62 queries; BM25 is higher in 8. These queries are harder than
the Mumbai set: half are realistic memories from travel blogs, and many of their places are not in the data.

**e) Why searches fail: mostly coverage.** On realistic memories paraphrased from public travel blogs, we examined every
Recall query whose right place was not in the top 5 (38 queries): **21 were places not in our data at all**, and 5 more
were in the data without enough text to be searchable. Only 1 was a language-understanding failure
([failure analysis](evaluation/web_sourced/failure_analysis_v1.json)). Coverage is the main limit, which is why our aim
(section 4) depends on more local data.

**Where ranking still misses:** similar places can outrank the target. "Gateway of India" queries often return the Ferry
Wharf next to it; Powai Lake loses to Tulsi and Vihar lakes, which also have hills and crocodiles; and a query about the
Siddhivinayak temple's Tuesday crowds usually returns a Hanuman temple. Very short queries such as "a place to meditate"
can tie, so the site suggests adding details.

**f) Gibberish and off-topic text get no results.** A simple rule check (no model) refuses keyboard mashing, repeated
characters and repeated words before any API call; after embedding, if even the best match anywhere scores below 0.52,
the site says the text doesn't look like a place description and offers "show closest places anyway". On our test set
this refused **0 of 305 real queries**, 27 of 30 gibberish and 10 of 12 off-topic inputs
([results](evaluation/nonsense_floor_results.json)).

**Caveats:** the test queries were written by the team with AI help and were not checked by native speakers (lowest
confidence for Bodo, Kashmiri, Manipuri and Santali). There was no independent user study.

## 10. Run it

```bash
cp .env.example .env            # set PARAM2_API_KEY (server-side only)
uv venv .venv && uv pip install --python .venv/bin/python -r deploy/requirements.txt mwparserfromhell pytest
(cd frontend && npm install && npm run build)

scripts/run_pipeline.sh                      # fetch → normalise → merge → enrich → audit (resumable)
.venv/bin/python scripts/build_index.py      # Param 2 document embeddings → data/index/
bash scripts/serve.sh                        # API + website at http://localhost:8765
.venv/bin/python -m pytest -q backend/tests  # 31 tests
bash evaluation/run_evals.sh                 # evaluation (see evaluation/README.md)
```

The database and index are not committed; the pipeline rebuilds them. To deploy on a server:
`bash deploy/push.sh <host> <key.pem>` (nginx + systemd, per-IP rate limits; see `deploy/`).

## 11. Privacy

Search text is sent to Param 2 to make an embedding; a privacy note at the foot of every page says so. It is never
logged or stored. GPS is optional, used only for distance filters, and never sent to the model. Map tiles and photos load
from OpenStreetMap and Wikimedia. Feedback is anonymous and never changes the index. Only public places are included.

## 12. Limitations

Coverage is partial (section 4), and small local places with no open source are missing. Hinglish is barely measured.
Very long memories dilute the details that matter. Distances are straight-line. The test queries are not independent.
See [`docs/limitations.md`](docs/limitations.md).

## Credits

**Data:** contributors to Wikipedia, Wikivoyage, Wikidata, OpenStreetMap and Wikimedia Commons (licences in section 8).
**Model:** BharatGen Param 2 Embedding. **Software:** FastAPI, NumPy, SQLite, mwparserfromhell, React, Vite, Leaflet and
nginx. **Built by:** Jay Gupta. AI coding assistants helped write code and test queries; none run inside the product.
