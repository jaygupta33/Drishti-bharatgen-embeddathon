# Every model call in Pata

**The only model Pata uses is BharatGen Param 2 Embedding** (`param2-embedding`). Every call goes through one adapter,
`backend/app/services/param2.py` → `Param2Client`. No other module talks to a model. Check:
`grep -rnE "openai|anthropic|gemini|transformers|sentence_transformers|/embeddings" backend scripts frontend/src`
(the only hit for `/embeddings` is the adapter).

## API contract (observed, not documented to us)
- `POST {PARAM2_API_BASE_URL}/embeddings`, `Authorization: Bearer <key>`, body `{"model": "param2-embedding", "input": str | [str]}`.
- Response `data[].embedding`: **2048 floats, L2-normalised** (norm ≈ 1.0). Pata re-normalises anyway and rejects wrong dimensions.
- No query/document task mode is documented, so queries and documents use the same call.
- Batches of 16 work (`PARAM2_BATCH_SIZE`). Token limit, rate limit and quota were not documented. The key is "limited usage".

## Call sites (complete list)
| # | `purpose` logged | File → function | When | Input text | Output | Used for |
|---|---|---|---|---|---|---|
| 1 | `index_documents` | `scripts/build_index.py` → `main()` → `Param2Client.embed_documents` | offline, only for records whose embedded text changed (content-hash cache) | standardized whole-place description, ≤ ~1.6k chars, no prices/hours/phones/URLs | 2048-d vector per place, stored in `data/index/v*/vectors.npy` | the semantic index |
| 2 | `query_discover` | `backend/app/main.py` → `discover()` → `embed_query` | each Discover search | the user's query text, unchanged | 1 vector, in memory only | cosine against eligible places |
| 3 | `query_recall` | `backend/app/main.py` → `recall()` → `embed_query` | each **new** Recall search (refinement reuses the in-memory vector, so no call) | the user's memory text, unchanged | 1 vector, kept in RAM for 30 min with the session | cosine; refinement only filters |
| 4 | `evaluation_query` | `scripts/evaluate.py` → `main()` → `embed_query` | evaluation runs only | labelled evaluation query (seed set or web-sourced paraphrase) | 1 vector, cached in `evaluation/private/query_vectors.sqlite` (git-ignored) | metrics |
| 5 | `evaluation_ablation_documents` | `scripts/evaluate.py --ablation`, `scripts/experiments.py` → `embed_documents` | evaluation only | ablation variants of place texts (source-only, with/without OSM sentence) | vectors in the document cache | A/B/C experiments |

**No model call** happens for Place Twin or compare (both use stored document vectors), refinement, question selection,
place-name detection, filters, map-area search, distances, maps, photos, evidence, name lookup, feedback or the About page.
GPS coordinates never reach the model.

## Totals (from the `model_calls` table, 16 Dec 2026, 22:30 IST)
| purpose | calls | texts | prompt tokens |
|---|---|---|---|
| index_documents | 174 | 2,774 | 521,647 |
| evaluation_ablation_documents | 7 | 98 | 26,071 |
| evaluation_query | 107 | 107 | 3,422 |
| query_recall | 33 (1 HTTP 500) | 33 | 691 |
| query_discover | 19 | 19 | 378 |
| **total** | **340** | | **≈552k** |

Not in the table: the two pre-start contract-check requests at 16:57 IST (see `organizer_questions.md` Q1).
Live summary: `GET /api/audit/model-calls`, also shown on the About page.

## Compliance timeline
- Official start: 16 Dec 2026, 18:00 IST. First logged Param 2 call: 18:17 IST. First public-data download: 18:00:27 IST.
- Pre-start activity (code, plus a two-request API smoke test) is disclosed in `docs/organizer_questions.md` Q1. Git history is unmodified.
- API access ends 17 Dec 2026, 18:00 IST. After that, new searches fail with an explicit message, as described below.

## Quota practice
- Estimate before spending: `build_index.py --dry-run` prints how many texts need embedding and how many are cached.
- A content-hash cache (`data/cache/embeddings.sqlite`) prevents re-embedding unchanged text. Rebuilding with a different
  text variant that was already embedded costs zero tokens.
- The OSM sentence was removed from embedded text (decision on dev splits), so OSM refreshes no longer trigger re-embedding.
- When the key's quota is exhausted, the provider returns an error. Pata reports "Param 2 unavailable (key rejected or
  quota exhausted)" and **does not** switch models. The key lives only in the server-side `.env`, which the user updates.

## Logging
Each call writes `ts, purpose, text_count, prompt_tokens, latency_ms, status, error` to `model_calls`.
**Raw text is never logged.** The server log has no query text either (uvicorn access logs show paths only; queries are POST bodies).

## Failure behaviour
Missing key → `503 param2_unavailable`. 401/403 → "key rejected (expired or invalid)". 429/5xx → bounded retries with
`Retry-After`, then 503. **There is no fallback model.**
