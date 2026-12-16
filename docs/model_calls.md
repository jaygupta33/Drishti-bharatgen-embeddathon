# Every model call in Pata

**The only model Pata uses is BharatGen Param 2 Embedding** (`param2-embedding`), through one adapter:
`backend/app/services/param2.py` → `Param2Client`. No other module imports an HTTP client for a model. You can check this with
`grep -rn "embeddings\|openai\|anthropic\|gemini\|transformers\|sentence_transformers" backend scripts`.

## API contract (verified by live smoke test on 2026-12-16, not assumed)
- `POST {PARAM2_API_BASE_URL}/embeddings`, `Authorization: Bearer <key>`, body `{"model": "param2-embedding", "input": str | [str]}`
- Response: OpenAI-style `data[].embedding`, **2048 dimensions**, already L2-normalised (norm ≈ 1.0). Pata re-normalises anyway.
- No query/document task mode is documented, so queries and documents use the same call. If organizers document a mode, set it in `Param2Client`.
- Batch input arrays work (default batch 16, `PARAM2_BATCH_SIZE`). Token limit, rate limit and quota were not documented to us.

## Call sites
| # | Purpose (`model_calls.purpose`) | Where | When | Input |
|---|---|---|---|---|
| 1 | `index_documents` | `scripts/build_index.py` | offline, once per changed record | standardized whole-place description (≤ ~1.6k chars) |
| 2 | `query_discover` | `POST /api/search/discover` | each Discover search | user's query text |
| 3 | `query_recall` | `POST /api/search/recall` | each new Recall search (refinement reuses the in-memory vector: **no** call) | user's memory text |
| 4 | `evaluation_query` | `scripts/evaluate.py` | evaluation runs | labelled evaluation queries (cached privately to avoid repeat calls) |
| 5 | `evaluation_ablation_documents` | `scripts/evaluate.py --ablation` | evaluation only | source-only variant of each place text |

**No model calls** for Place Twin (it reuses the stored document vector), refinement, question selection, filters, distances,
maps, photos, evidence, name lookup, feedback or the coverage page.

## Logging
Each call writes `ts, purpose, text_count, prompt_tokens, latency_ms, status, error` to the `model_calls` SQLite table.
**Raw text is never logged.** Live summary: `GET /api/audit/model-calls` (also shown on the About page).

## Failure behaviour
Missing key → `503 param2_unavailable`. 401/403 → "key rejected (expired or invalid)". 429/5xx → bounded retries with
`Retry-After`, then 503. **There is no fallback model.** Browsing, name lookup, filters and Place Twin keep working on stored data.
