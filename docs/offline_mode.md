# Offline mode and API expiry

Competition API access ends **17 Dec 2026, 18:00 IST**. What keeps working depends on organizer answers
(`organizer_questions.md` Q2–Q4).

| Feature | Needs Param 2 at request time? | After expiry |
|---|---|---|
| Discover, Recall (new search) | **Yes**: the query must be embedded | Explicit "Param 2 unavailable" message. No fallback model |
| Recall refinement within a live session | No (vector kept in memory 30 min) | Works until the session expires |
| Place Twin, compare | No (stored document vectors) | Works **if** keeping vectors is allowed (Q2, Q3). Otherwise turn it off with `PATA_FEATURE_TWIN=0` |
| Browse, name lookup, place details, evidence, facts, map, filters | No | Works |
| Evaluation re-runs | Only for uncached queries | Cached query vectors (`evaluation/private/`) reproduce the reported numbers if retention is allowed |

## Running without a key
Leave `PARAM2_API_KEY` empty. `/api/health` reports `param2.configured=false`, and the UI shows a banner saying new
semantic searches cannot run. Nothing silently degrades into keyword search.

## If vectors must be deleted
```bash
rm -rf data/index/v* data/index/CURRENT data/cache/embeddings.sqlite evaluation/private/query_vectors.sqlite
```
The app then serves browsing and lookup only. With a valid key, `build_index.py` rebuilds the index (cost estimate first:
`--dry-run`).

## Demo without live API
A recorded walkthrough (GIF/screens) is the fallback for judges if no key is available. It was recorded against the live API
before expiry and is labelled with its date.
