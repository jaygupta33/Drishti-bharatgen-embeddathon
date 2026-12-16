# Questions for the organizers (prioritised)

Send through the official Techfest doubt channel. **None of these has been answered yet. We do not claim compliance
has been confirmed.** Until an answer arrives, Pata runs the safe baseline: user-confirmed eligibility filters → Param 2
embeddings → direct cosine → stable ID tie-break. Each feature that depends on an answer has a server-side switch
(`.env`, no code change), listed under each question.

---

## 1. Work done before the official start (18:00 IST, 16 Dec 2026). Is this acceptable?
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

## 2. Place Twin compares stored document vectors. Is that allowed?
Place Twin (and `/api/compare`) uses the **stored Param 2 vector of the reference place's description** as the query, with
no new model call, and ranks other places by direct cosine. The API exposes no query/document task mode, so we cannot
re-embed "as a query". **Is document-to-document similarity of stored Param 2 vectors permitted?**
*Switch:* `PATA_FEATURE_TWIN=0` turns off Place Twin, compare and "Find similar" (API returns 403, UI hides them).

## 3. May we keep embedding vectors after the API window?
Pata stores 2048-dim document vectors (`data/index/v*/vectors.npy`) and an evaluation-query vector cache
(`evaluation/private/query_vectors.sqlite`). **May they be kept after 17 Dec 18:00 IST for judging and offline
demonstration? Must they be deleted, and when?** If deletion is required, the procedure is in `docs/offline_mode.md`.

## 4. How will judges test after the API expires?
Fresh Discover and Recall queries need Param 2. After expiry, Pata shows an explicit "Param 2 unavailable" state (no fallback
model). Browsing, name lookup, filters, place details and (if Q2/Q3 allow) Place Twin still work from stored data.
**Will judges get extended API access, should we provide a recorded walkthrough, or should judges run their own key?**

## 5. Is aspect aggregation (multiple Param 2 vectors per place) allowed?
Not implemented. A "Place DNA" variant would embed several aspect texts per place (history, nature, activities) and
combine their similarities. **Would combining several Param 2 similarities count as a prohibited re-ranker or score fusion?**
We will not build it without an explicit yes.

---

## Other open points (lower priority)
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
