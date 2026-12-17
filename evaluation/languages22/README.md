# All 22 scheduled languages: search, names and interface (17 Dec 2026)

## 1. Search evaluation (10 Mumbai queries per language)

Eight queries adapted from the Mumbai benchmark plus the two probe queries, each written in English and all 22 Eighth Schedule
languages (230 queries). Production ranking: Mumbai scope, "Everything" kinds,
direct Param 2 cosine over 185 searchable places. Keyword = the evaluation-only token-overlap baseline from `scripts/evaluate.py` on the
same places. **Caveats:** queries were written by the team with AI help and not checked by speakers (confidence column);
10 queries per language is small; the same 10 meanings are reused across languages. Script:
`scripts/experiments/languages22_eval.py`; queries: `eval_queries.py`, `probe_queries.json`; raw: `eval_results.json`.

| Language | Query confidence | Param 2 Hit@1 | Param 2 Hit@3 | Param 2 MRR | Keyword Hit@1 | Keyword MRR |
|---|---|---|---|---|---|---|
| English | high | 0.8 | 1.0 | 0.88 | 0.9 | 0.93 |
| Hindi | high | 0.7 | 0.9 | 0.80 | 0.0 | 0.05 |
| Marathi | high | 0.4 | 0.9 | 0.67 | 0.0 | 0.06 |
| Tamil | high | 0.5 | 0.8 | 0.68 | 0.0 | 0.05 |
| Telugu | high | 0.6 | 0.8 | 0.70 | 0.1 | 0.17 |
| Kannada | high | 0.5 | 0.7 | 0.64 | 0.0 | 0.06 |
| Malayalam | high | 0.5 | 0.8 | 0.66 | 0.1 | 0.13 |
| Bengali | high | 0.5 | 0.8 | 0.66 | 0.2 | 0.22 |
| Gujarati | high | 0.6 | 0.9 | 0.76 | 0.1 | 0.13 |
| Punjabi | high | 0.6 | 0.9 | 0.72 | 0.1 | 0.17 |
| Odia | medium | 0.5 | 0.8 | 0.64 | 0.2 | 0.22 |
| Assamese | medium | 0.4 | 0.8 | 0.60 | 0.1 | 0.17 |
| Nepali | high | 0.6 | 0.8 | 0.69 | 0.0 | 0.08 |
| Urdu | high | 0.6 | 0.9 | 0.74 | 0.1 | 0.21 |
| Sanskrit | medium | 0.7 | 0.7 | 0.77 | 0.1 | 0.14 |
| Konkani | medium | 0.4 | 0.8 | 0.62 | 0.0 | 0.08 |
| Maithili | medium | 0.6 | 0.8 | 0.72 | 0.0 | 0.05 |
| Dogri | medium | 0.5 | 0.9 | 0.68 | 0.0 | 0.08 |
| Sindhi | medium | 0.5 | 0.8 | 0.65 | 0.3 | 0.32 |
| Kashmiri | low | 0.3 | 0.7 | 0.50 | 0.3 | 0.32 |
| Bodo | low | 0.4 | 0.5 | 0.50 | 0.0 | 0.10 |
| Manipuri (Bengali script) | low | 0.6 | 0.8 | 0.71 | 0.1 | 0.13 |
| Santali (Ol Chiki) | low | 0.2 | 0.4 | 0.37 | 0.1 | 0.13 |

**Average over the 22 languages:** Param 2 Hit@1 0.51, Hit@3 0.78, MRR 0.66; keyword Hit@1 0.09, MRR 0.14. English: Param 2 MRR 0.88, keyword MRR 0.93.

- Keyword search only works when the query shares words with the English source text, so it fails in almost every Indian
  language; Param 2 carries the meaning across scripts.
- Weakest: Santali, Bodo, Kashmiri (all low-confidence translations, so partly translation error) and Sanskrit/Kannada on Hit@3.
- Hardest targets: Powai Lake (top 3 in only 2 of 22 languages; loses to Tulsi Lake, Vihar Lake and Coastal Road
  Promenade, and the other two lakes also have hills and crocodiles) and Gateway of India (top 3 in 6 of 22; loses to
  the Ferry Wharf, where island boats actually leave). Siddhivinayak and Marine Drive are usually 2nd or 3rd rather than first.

## 2. Place names in each language (name lookup)

Wikidata labels and aliases (CC0). The first fetch requested 15 of the 22 languages; on 17 Dec we fetched Bodo, Dogri, Kashmiri,
Konkani, Maithili, Manipuri, Santali and Sindhi (`scripts/ingest/wikidata_more_names.py`, applied by `scripts/apply_more_names.py`;
621 names). Names are used for lookup and place-name detection only; the embedded text and index are unchanged.
Lookup test: up to 30 random Wikidata labels per language typed into name lookup ([`name_lookup_results.json`](../../docs/evidence/languages22/name_lookup_results.json)).

| Language | Places with a name | Lookup: right place first |
|---|---|---|
| Assamese | 170 | 30/30 |
| Bengali | 625 | 30/30 |
| Bodo | 0 | no names on Wikidata |
| Dogri | 0 | no names on Wikidata |
| Gujarati | 383 | 30/30 |
| Hindi | 1051 | 30/30 |
| Kannada | 725 | 30/30 |
| Kashmiri | 180 | 30/30 |
| Konkani | 66 | 30/30 |
| Maithili | 118 | 30/30 |
| Malayalam | 791 | 30/30 |
| Manipuri | 14 | 14/14 |
| Marathi | 560 | 30/30 |
| Nepali | 163 | 30/30 |
| Odia | 221 | 30/30 |
| Punjabi | 453 | 30/30 |
| Sanskrit | 230 | 30/30 |
| Santali | 111 | 29/30 |
| Sindhi | 33 | 30/30 |
| Tamil | 1197 | 30/30 |
| Telugu | 711 | 30/30 |
| Urdu | 512 | 30/30 |

Exact Wikidata spellings are found; a user's own spelling often is not (lookup is substring matching, no transliteration).

## 3. Interface languages

| Level | Languages |
|---|---|
| Full interface | English, Hindi, Marathi |
| Core interface (search, filters, buttons, hints, privacy notice where translated, Recall questions); the rest in English | Tamil, Telugu, Kannada, Malayalam, Bengali, Gujarati, Punjabi, Odia, Assamese, Nepali, Urdu, Sindhi, Konkani, Maithili, Dogri, Sanskrit |
| Not offered (team could not write them reliably) | Bodo, Kashmiri, Manipuri, Santali |

All 16 added languages were written by the team with AI help and **need review by native speakers**. Searching works in all 22
languages regardless of the interface language. Files: `frontend/src/i18n_more.ts`, `backend/app/services/questions_more.py`.

Every query with its English meaning and top 3 results: [`QUERIES_AND_RESULTS.md`](QUERIES_AND_RESULTS.md).

## 4. Earlier probe (2 queries per language)

See `probe_queries.json` / [`results.json`](../../docs/evidence/languages22/results.json): target first in 33 of 44, top 3 in 42.
