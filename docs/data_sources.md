# Data sources

All data is public and openly licensed. Every raw response is cached with its retrieval time in `data/raw/<source>/`
(git-ignored) and is fetched politely: sequential requests, a User-Agent with an optional contact, Retry-After, backoff
and a failed-request queue. **All fetching started after 18:00 IST on 16 Dec 2026** (earliest `retrieved_at` 18:00:27 IST).

| Source | What we take | License / attribution | How it is used | Code |
|---|---|---|---|---|
| **Wikivoyage** (en) | Destination pages for 8 states (40 longest per state), their lead, "Understand" section and See/Do listings, pinned to a revision | CC BY-SA 4.0, "Wikivoyage contributors", revision link per excerpt | Main experiential text; listings become places | `scripts/ingest/wikivoyage.py` |
| **Wikidata** | Entities for destinations and listings (labels/aliases in 15 languages, extended on 17 Dec to Bodo, Dogri, Kashmiri, Konkani, Maithili, Manipuri, Santali and Sindhi; P31 class, P625 coords, P2044 elevation, sitelinks). **Expansion:** SPARQL by state (P131*) × category group (worship, forts/palaces, caves, water, nature, heritage incl. ASI monuments), only items with coordinates and an English Wikipedia article, ranked by sitelinks | CC0 | Identity, coordinates, multilingual names, category | `scripts/ingest/wikidata.py`, `wikidata_expand.py` |
| **Wikipedia** (en) | Lead paragraph (intro extract) of linked articles, with revision | CC BY-SA 4.0 | Adds description text for places with thin Wikivoyage text | `scripts/ingest/wikipedia.py` |
| **OpenStreetMap** via Overpass | Named features in 0.1° cells around each place: water, waterfalls, peaks, forts, worship, beaches, caves, museums, coastline… | ODbL 1.0, © OpenStreetMap contributors | Three-state facts by straight-line distance, "Mapped nearby" list, multilingual aliases (QID or same name within 200 m). **Not** in the embedded text | `scripts/ingest/osm.py` (`--build-from-cache`) |
| **Wikimedia Commons** | One photo per place, only CC0 / PD / CC BY / CC BY-SA, with author and license | Per file | Display only | `scripts/ingest/commons.py` |

## Current counts (live index `v20261217T080943Z`; `evaluation/index_integrity_results.json`)
- 3,076 places: **2,179 searchable** + 897 browse-only (under 160 characters of source text, or positioned only at a town
  centre without a Wikidata identity).
- Searchable by state: Maharashtra 449, Kerala 351, Karnataka 348, Tamil Nadu 306, Rajasthan 259, Uttarakhand 226,
  Himachal Pradesh 159, Goa 81. Greater Mumbai: 185.
- Coordinates of searchable places: 1,213 Wikidata, 960 Wikivoyage, 6 approximate (town centre). Approximate places get
  no directions link, no OSM facts and a dashed uncertainty circle on the map.
- 1,482 places with a licensed photo. Place names in 20 of the 22 scheduled languages (Bodo and Dogri have none on Wikidata).

## How coverage was expanded
`wikidata_expand.py discover → select (≤40 per group, ≤150 per state, existing QIDs excluded) → entities → wikipedia → commons`,
then `build_places.py` and `build_index.py`. Selection is systematic, by state × category × sitelinks, plus a Mumbai pilot
from Wikipedia's lists of Mumbai attractions and heritage structures. **Places missing from the evaluation sets are never
added one by one.**

## What is not used
No scraped reviews, no Google data, no proprietary maps, no machine translation, and no Reddit or other forum text in the
product. Forum posts appear only as short assistant paraphrases in the evaluation set, with URLs (`docs/evidence/source_manifest.csv`).
