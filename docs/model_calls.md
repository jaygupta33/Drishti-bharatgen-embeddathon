# Every model call in Pata

**The only model Pata uses is BharatGen Param 2 Embedding** (`param2-embedding`). Every call goes through one adapter,
`backend/app/services/param2.py` → `Param2Client`. No other module talks to a model. Check:
`grep -rnE "openai|anthropic|gemini|transformers|sentence_transformers|/embeddings" backend scripts frontend/src`
(the only hit for `/embeddings` is the adapter).

## API contract (documented by BharatGen and verified on the endpoint: `docs/param2_capability_evaluation.md`)
- `POST {PARAM2_API_BASE_URL}/embeddings`, `Authorization: Bearer <key>`, body `{"model": "param2-embedding", "input": [str], "instruction"?: str, "dimensions"?: int}`.
  The adapter refuses any other request field.
- Response `data[].embedding`: **2048 floats, L2-normalised**. Pata re-normalises anyway and rejects wrong dimensions.
  `usage.prompt_tokens` and `usage.cost` (0.0001 per token) are reported per request.
- **Queries** are sent with the documented retrieval instruction `Retrieve text based on user query.` (adds 7 tokens);
  **documents** are sent without one, as the model card specifies. Adopted after a dev experiment and confirmed on held-out.
- Input limit **2048 tokens**; longer input is silently truncated by the endpoint, so Recall refuses inputs that reach it.
- Batches of 16 work (`PARAM2_BATCH_SIZE`). Rate limit and quota were not documented. The key is "limited usage".

## Call sites (complete list)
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

## Totals (from the `model_calls` table, 17 Dec 2026, 02:40 IST)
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
