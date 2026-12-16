# Data sources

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

## Current counts (16 Dec 2026, 22:30 IST; `data/processed/audit_report.json`)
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

## Coverage expansion (in progress)
`wikidata_expand.py discover → select (≤40 per group, ≤150 per state, existing QIDs excluded) → entities → wikipedia → commons`,
then `build_places.py` and `build_index.py`. Selection is systematic, by state × category × sitelinks. **Places missing from
the evaluation sets are diagnostics: they are never added one by one.** Some Wikidata SPARQL groups time out on the public
endpoint. The script retries those one class at a time and records any group that still fails.

## What is not used
No scraped reviews, no Google data, no proprietary maps, no machine translation, and no Reddit or other forum text in the
product. Forum posts appear only as short assistant paraphrases in the evaluation set, with URLs (`evaluation/source_manifest.csv`).
