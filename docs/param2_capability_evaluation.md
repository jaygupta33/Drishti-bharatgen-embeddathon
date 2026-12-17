# Param 2 Embedding: capability evaluation for Drishti

All numbers below were measured on the competition endpoint. Nothing in this document comes from the model card unless
it says so. Dev and held-out results are kept apart: every configuration choice was **fixed on dev before the held-out
queries were scored**, and the fixed decision was committed first (git history shows the order).

Model: **BharatGen Param 2 Embedding** (`param2-embedding`). This is the only model Drishti uses. Ranking is direct cosine
similarity with a stable ID tie-break, after filters the user confirms. There is no re-ranker, no fusion and no second
model.

## 1. What the documentation says, and what we verified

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

Probe: `scripts/experiments/probe_instruction.py` → `docs/evidence/param2/endpoint_probe.json`. The adapter only accepts
the documented request fields (`instruction`, `dimensions`); anything else raises, and a test covers this.

Measured characters per token (API counts, one request per script): English 3.36, Hindi 3.43, Marathi 3.53,
Tamil 3.54, romanised Hinglish 2.52 (synthetic sample).

## 2. Query instruction (Priority 1): ADOPTED in production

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

Files: `docs/evidence/param2/instruction_experiment_{dev,heldout}.json`.

**Production change:** `PARAM2_QUERY_INSTRUCTION` defaults to the documented string, and Discover and Recall send it.
Setting it to empty restores the old behaviour. Re-indexing was not needed.

## 3. Context length (Priority 2)

Method: `scripts/experiments/test_context_length.py` → `docs/evidence/context_length_results.json`.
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

## 4. Needle in a haystack (Priority 3): synthetic diagnostic

Method: `scripts/experiments/needle_in_haystack.py` → `docs/evidence/needle_results.json`, heatmap
`docs/evidence/needle_heatmap.svg`.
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
- This is a synthetic diagnostic. It does not measure Drishti's real data.

## 5. Place description length (Priority 4)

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

**Dev** (n = 22 queries; the decision was fixed in `docs/evidence/description_decision_frozen.json` before held-out):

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
- Record: `docs/evidence/index_decision_v20261217T063519Z.json`.

## 6. Embedding dimension (Priority 6): keep 2048

Method: `scripts/experiments/dimension_ablation.py` → `docs/evidence/dimension_ablation.json`. Cached vectors only, with
**no model calls**. Query and document vectors are prefix-truncated and re-normalised, which matches the server's
`dimensions` output exactly.

Setup: production index (1,246 vectors) with production query encoding.

| Dims | Index size (float32) | Search matmul per query | Dev MRR | Dev Hit@5 | Held-out MRR | Held-out Hit@5 |
|---|---|---|---|---|---|---|
| **2048** | 10.3 MB | 0.031 ms | **0.489** | **0.696** | **0.276** | **0.433** |
| 1024 | 5.2 MB | 0.009 ms | 0.478 | 0.696 | 0.268 | 0.400 |
| 512 | 2.6 MB | 0.005 ms | 0.415 | 0.652 | 0.217 | 0.367 |
| 256 | 1.3 MB | 0.003 ms | 0.353 | 0.522 | 0.194 | 0.367 |

Marathi suffers most from truncation (dev Hit@5 0.6 → 0.0 at 256). Search time and memory are negligible at Drishti's
scale, so **2048 stays**.

## 7. Long Memory Search (Priority 5)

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
`docs/evidence/long_memory_results.json`.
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
Drishti may not use an LLM to extract clues, or fusion or re-ranking. So the honest response is guidance:
- For memories over 400 characters, the page now advises that details about the place itself help, that personal
  narrative does not, and that the most distinctive details should come first.
- Real long memories usually contain several place details, so this synthetic setting is a pessimistic bound. It is
  still the main limitation of Long Memory Search.

## 8. Token use (experiments)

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

When these experiments were run, all calls totalled 982k tokens (index builds 638k). Current totals: `docs/model_calls.md`.

## 9. Limitations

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

## 10. Param 2 vs keyword, fuzzy and regex search (same data, same filters)

Script: `scripts/experiments/baselines_compare.py` → `evaluation/baseline_comparison.json`. It makes no model calls.

Only the scoring method changes. Everything else is identical:
- The live index `v20261217T080943Z` (2,179 places; re-run 17 Dec after the Mumbai enrichment and the venue
  reclassification).
- The same 62 Discover and Recall queries with a searchable target (seed and web-sourced, all splits).
- The same user-confirmed filters and default place kinds.
- The same stable tie-break and the same metrics.

The keyword methods index every name and alias in every language, which is more text than Param 2 sees, to give them
their best chance. A place with no keyword overlap counts as not retrieved. No other embedding model is compared,
because Drishti may use only Param 2.

All queries (n=62):

| Method (no other AI model) | Hit@1 | Hit@5 | Hit@10 | Hit@20 | MRR |
|---|---|---|---|---|---|
| **Param 2 Embedding (Drishti)** | **0.242** | **0.484** | **0.516** | **0.581** | **0.348** |
| BM25 (standard search-engine ranking) | 0.113 | 0.210 | 0.258 | 0.274 | 0.160 |
| TF-IDF keyword matching | 0.097 | 0.210 | 0.242 | 0.274 | 0.152 |
| Fuzzy character-trigram matching | 0.032 | 0.145 | 0.226 | 0.323 | 0.091 |
| Regex name/alias matching | 0.000 | 0.000 | 0.016 | 0.032 | 0.003 |
| Random order (exact expectation) | 0.001 | 0.007 | 0.013 | 0.026 | 0.006 |

**Dev vs held-out MRR:**

| Method | Dev (n=22) | Held-out (n=40) |
|---|---|---|
| Param 2 | 0.536 | 0.244 |
| BM25 | 0.198 | 0.139 |
| Regex name matching | 0.005 | 0.001 |

**Per query:**
- Param 2 vs BM25: Param 2 ranks the right place higher in 36 queries, BM25 in 8, and 18 tie (two-sided sign test
  p = 3×10⁻⁵).
- Held-out only: 20 vs 7 (p = 0.02).

**By query language (MRR):**

| Language | n | Param 2 | BM25 | Regex |
|---|---|---|---|---|
| English | 11 | 0.560 | **0.640** | 0.000 |
| Hindi | 23 | **0.337** | 0.012 | 0.000 |
| Marathi | 16 | **0.240** | 0.065 | 0.000 |
| Tamil | 8 | **0.316** | 0.019 | 0.000 |
| Hinglish | 4 | 0.316 | 0.354 | 0.040 |

By mode (MRR): Recall 0.365 vs BM25 0.183. Discover 0.227 vs 0.005 (n=8).

By query set (Hit@5): seed 0.786 vs BM25 0.464. Web-sourced 0.235 vs BM25 0.000.

**Readings:**
- **Keyword and regex search almost never work for Drishti's real use.** People describing a place in Hindi, Marathi or
  Tamil share no words with English place descriptions, so BM25 nearly never finds the right place. Regex name matching
  fails by design: in Recall the user doesn't know the name.
- Param 2's multilingual embeddings carry the meaning across scripts.
- **Honest exception:** for English queries, and the 4 romanised Hinglish ones, BM25 is as good or slightly better
  (n=11 and 4), because those queries share words with the English place text.
- These numbers are conditional on the target being in the index. Coverage limits all methods equally.
