# Evaluation: method and details

The results (test queries, what Drishti returned, how often it was right, the keyword comparison and charts) are in
[`README.md`](README.md). This page explains how the tests were built and run. Every number comes from real searches with
the production ranking (website filters → Param 2 embeddings → direct cosine → stable ID tie-break). Nothing was tuned on
the test queries.

## The test sets

| Set | Queries | How it was made | File |
|---|---|---|---|
| **Mumbai test queries** | 32 (English 14, Hindi 8, Marathi 6, Hinglish 4) | Written by the team (with AI help) from general knowledge of Mumbai, describing places without naming them, before the results were seen | [`mumbai/benchmark_v1.jsonl`](mumbai/benchmark_v1.jsonl) |
| **22 languages** | 10 queries × 22 scheduled languages + English (230) | The same 10 Mumbai descriptions written in every language; English meanings are listed with the results | [`languages22/eval_queries.py`](languages22/eval_queries.py), [`languages22/probe_queries.json`](languages22/probe_queries.json) |
| **Mixed set** | 62 with a findable answer (English, Hindi, Marathi, Tamil, Hinglish) | 28 team-written stress queries plus 34 real travel memories and requests from public blogs and forums, paraphrased in the same language with place names removed | [`web_sourced/queries_web_v1.jsonl`](web_sourced/queries_web_v1.jsonl) |

**Web-sourced memories.** Pages: Hindi travelogues (ghumakkar.com), Marathi travelogues and advice threads
(maayboli.com), Tamil and English personal blogs, and Travel Stack Exchange
([source list](../docs/evidence/source_manifest.csv)). An AI assistant wrote a short same-language paraphrase of each,
keeping only details the author wrote and removing names. A leakage check confirmed no query copies text from the indexed
descriptions (maximum 6-gram overlap 0.26, none flagged; [report](../docs/evidence/web_sourced/leakage_report.json)). Queries were split into
dev and held-out groups by source page and destination, and every design choice was fixed on dev only.

## How each method was scored

- **Drishti:** the query is embedded once by Param 2 with the documented query instruction; places are ranked by cosine
  similarity after the same filters the website uses (Mumbai pilot; places and towns).
- **Keyword search (TF-IDF):** counts the words a query shares with each place's description, weighting rare words
  more. A place sharing no word with the query is "not found".
- **BM25, fuzzy character matching, regex name matching** (mixed set only): standard non-AI search methods over the same
  places, filters and queries ([`scripts/experiments/baselines_compare.py`](../scripts/experiments/baselines_compare.py)).
- Keyword methods are used **only for this comparison**; the website ranks by Param 2 alone.

## Is the data indexed correctly?

[`index_integrity.py`](index_integrity.py) checks the index without any model calls
([results](index_integrity_results.json)). All checks pass:
- each of the 2,179 searchable places has exactly one vector;
- every vector was made from the place's current text and is byte-for-byte what Param 2 returned;
- all vectors have 2,048 dimensions and unit length;
- every place has coordinates and a licensed, linked source.

## Why searches fail

On the web-sourced memories, every Recall query whose right place was not in the top 5 (38) was given one main cause
([analysis](../docs/evidence/web_sourced/failure_analysis_v1.json)):

| Main cause | Queries |
|---|---|
| Place not in our data | 21 |
| In our data, but without enough text to be searchable | 5 |
| The remembered details are not in the place's description | 5 |
| Several places fit equally well | 4 |
| A generic listing outranked it | 1 |
| Language understanding failure | 1 |
| Outside the covered states | 1 |

**Coverage, not the model, is the main limit.**

## Gibberish and off-topic text

A rule check (no model) refuses keyboard mashing and repeated characters or words. After embedding, a query whose best
match anywhere scores below 0.52 is answered with "this doesn't look like a place description", plus a "show closest
places anyway" button. On 305 real queries it refused none; it caught 27 of 30 gibberish and 10 of 12 off-topic inputs
([results](../docs/evidence/nonsense_floor_results.json)).

## Other Param 2 experiments

Context length, query instruction, description length, embedding dimensions and needle-in-a-haystack tests are reported
in [`docs/param2_capability_evaluation.md`](../docs/param2_capability_evaluation.md); their result files are in
[`docs/evidence/`](../docs/evidence/).

## Caveats

- The test queries were written by the team with AI help and were not checked by native speakers (lowest confidence for
  Bodo, Kashmiri, Manipuri and Santali).
- The web-sourced memories are AI paraphrases of real posts, not first-hand user queries.
- There was no independent user study.
