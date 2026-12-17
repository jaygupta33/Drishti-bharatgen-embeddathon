# 22-language probe (17 Dec 2026)

Two Mumbai queries in each of the 22 Eighth Schedule languages plus English, ranked by the production pipeline (Mumbai scope,
default kinds, direct cosine over 158 eligible places). **A probe, not a benchmark:** only 2 queries per language, both fairly
distinctive; the queries were written by the team with AI help, and translations marked *low* have not been checked by a speaker.
Q1 "a popular beach with many food stalls" → Juhu Beach or Girgaon Chowpatty. Q2 "a white dargah in the sea, reached by a narrow
walkway that goes under water at high tide" → Haji Ali Dargah. Queries: `probe_queries.json`; raw output: `results.json`;
script: `scripts/experiments/languages22_probe.py` (46 Param 2 calls, purpose `experiment_languages22`).

| Language | Translation confidence | Q1 rank | Q2 rank |
|---|---|---|---|
| English | high | 1 | 1 |
| Assamese | medium | 1 | 1 |
| Bengali | high | 1 | 1 |
| Bodo | low | 11 | 1 |
| Dogri | medium | 2 | 1 |
| Gujarati | high | 1 | 1 |
| Hindi | high | 1 | 1 |
| Kannada | high | 1 | 1 |
| Kashmiri | low | 2 | 3 |
| Konkani | medium | 1 | 2 |
| Maithili | medium | 1 | 1 |
| Malayalam | high | 1 | 1 |
| Manipuri (Bengali script) | low | 1 | 1 |
| Marathi | high | 1 | 2 |
| Nepali | high | 1 | 1 |
| Odia | medium | 1 | 1 |
| Punjabi | high | 1 | 3 |
| Sanskrit | medium | 1 | 1 |
| Santali (Ol Chiki) | low | 7 | 1 |
| Sindhi | medium | 3 | 1 |
| Tamil | high | 1 | 2 |
| Telugu | high | 1 | 1 |
| Urdu | high | 1 | 2 |

**Result (22 languages, 44 queries):** target at rank 1 in 33, in the top 3 in 42.
The two misses (Bodo Q1 rank 11, Santali Q1 rank 7) are both in low-confidence translations, so they may reflect translation errors
rather than the model.
