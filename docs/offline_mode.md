# Running without the Param 2 API

New searches need Param 2 to embed the query. Everything else works from stored data.

| Feature | Needs Param 2 at request time? | Without API access |
|---|---|---|
| Discover, Recall (new search) | **Yes**: the query must be embedded | Explicit "Param 2 unavailable" message. No fallback model |
| Recall refinement within a live session | No (vector kept in memory 30 min) | Works until the session expires |
| Place Twin, compare | No (stored document vectors) | Works. Can be turned off with `PATA_FEATURE_TWIN=0` |
| Browse, name lookup, place details, evidence, facts, map, filters | No | Works |
| Evaluation re-runs | Only for uncached queries | Cached query vectors (`evaluation/private/`) reproduce the reported numbers |

## Running without a key
Leave `PARAM2_API_KEY` empty. `/api/health` reports `param2.configured=false`, and the UI shows a banner saying new
semantic searches cannot run. Nothing silently degrades into keyword search.

## Deleting stored vectors
```bash
rm -rf data/index/v* data/index/CURRENT data/cache/embeddings.sqlite evaluation/private/query_vectors.sqlite
```
The app then serves browsing and lookup only. With a valid key, `build_index.py` rebuilds the index (cost estimate first:
`--dry-run`).
