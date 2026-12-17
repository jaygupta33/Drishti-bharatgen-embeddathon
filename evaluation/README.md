# Evaluation

Every number comes from real retrieval runs with direct cosine, the production ranking. Nothing here is fabricated or
tuned on test data.

## Start here (summary for judges, 17 Dec 2026, live index `v20261217T080943Z`)

**What we tested, and the answer:**

| Question | How | Result |
|---|---|---|
| Is the data indexed accurately? | `index_integrity.py` (no model calls) | **Yes.** 2,179 / 2,179 searchable places have exactly one vector; every vector was made from the place's current text and is byte-for-byte Param 2's output for it; all vectors 2,048-d and unit length; every place has coordinates and a licensed source. `index_integrity_results.json` |
| Can people find a place by its name in their language? | Name lookup, 30 random names per language | **Yes.** Right place first 30 / 30 in every language with names (Santali 29 / 30, Manipuri 14 / 14). `languages22/name_lookup_results.json` |
| Does describing a place find it? (Mumbai) | 32 queries, en / hi / mr / Hinglish | Hit@1 0.625, Hit@5 0.875, Hit@10 0.938, MRR 0.748. `mumbai/` |
| Does it work in all 22 languages? | 10 queries × 22 languages + English (230) | Param 2 Hit@1 0.51, Hit@3 0.78, MRR 0.66 vs keyword Hit@1 0.09, MRR 0.14. `languages22/` |
| Is Param 2 better than keyword search? | Same 62 queries, places and filters; only scoring changes | Param 2 MRR 0.350 vs BM25 0.161, TF-IDF 0.152, fuzzy 0.096, regex 0.003. `baseline_comparison.json` |
| Why do searches fail? | Every failed web-memory Recall query (38) given one cause | **Coverage:** 21 places are not in the data, 5 lack searchable text; 1 language failure. `web_sourced/failure_analysis_v1.json` |

**The main limit is coverage, not indexing or the model.** Open data (Wikipedia, Wikivoyage, Wikidata, OpenStreetMap,
Commons) describes well-known places but has little text for small local places. The data that would cover them (for
example the Google Places API) is paid and restricts storing its content. Sources and counts: the main
[README, section 8](../README.md#8-places-data-and-sources) and `index_integrity_results.json`.

**Test queries (all in this folder):**

| File | What |
|---|---|
| `languages22/QUERIES_AND_RESULTS.md` | Every 22-language query with its English meaning, expected place, rank and top 3 |
| `languages22/TEST_SHEET.md` | The same queries with a blank results column, for checking by hand on the live site |
| `languages22/eval_queries.py`, `probe_queries.json`, `meditation_queries.json` | The 22-language queries as data |
| `mumbai/benchmark_v1.jsonl` | The 32 Mumbai pilot queries with their target places |
| `web_sourced/queries_web_v1.jsonl` | 58 + 14 memories paraphrased from public travel blogs (sources in `source_manifest.csv`) |

**Evaluation scripts:**

| Script | Model calls | Output |
|---|---|---|
| `evaluation/run_evals.sh` | none by default; `--api` re-runs the Param 2 searches | runs everything below |
| `evaluation/index_integrity.py` | none | `index_integrity_results.json` |
| `scripts/experiments/baselines_compare.py` | none (cached query vectors) | `baseline_comparison.json` |
| `scripts/experiments/mumbai_eval.py` | 1 per query | `mumbai/results_*.json` |
| `scripts/experiments/languages22_eval.py`, `languages22_probe.py` | 1 per query | `languages22/eval_results.json`, `results.json` |
| `scripts/evaluate.py` | 1 per query (cached) | `results/report_*.json` |
| `evaluation/web_sourced/build_web_eval.py`, `failure_analysis.py` | none | the web-sourced set and its failure analysis |

The search and comparison scripts stay in `scripts/` because the tests and other scripts import them.

**Caveats:** test queries were written by the team with AI help and not checked by native speakers; the web-sourced
memories are AI paraphrases of real posts, not first-hand user queries; there was no independent user study.

---

## Detailed method and history

## Data sets
| Set | File | n | Origin | Use |
|---|---|---|---|---|
| **Seed (dev/stress)** | `evaluation/private/queries.jsonl` (git-ignored); generator in `dev_seed/` | 54 (30 in-corpus) | Written by the AI coding assistant **before any data was fetched**. Not independent user memories | development and stress testing; dev split used for decisions |
| **Web-sourced v1** | `web_sourced/queries_web_v1.jsonl` (built from `annotations_v1.json` by `build_web_eval.py`) | 58 (Recall 40, Discover 13, Twin 5) | Paraphrases of public travelogues and advice threads (see below) | main evaluation; dev / validation / test splits |
| Volunteers | — | 0 | none collected in time | — |

### How the web-sourced set was made (and what it is not)
- **Sources** (`evaluation/source_manifest.csv`, 33 pages): Hindi travelogues on ghumakkar.com, Marathi travelogues and
  advice threads on maayboli.com, a Tamil blog post, an English personal blog, and Travel Stack Exchange (CC BY-SA).
- **Not reachable:** Reddit (blocked to automated fetching; we respected that), IndiaMike (renders client-side), Team-BHP,
  Quora, MouthShut and BCM Touring (HTTP 403), Tripoto (HTTP 500). No workaround was attempted.
- **Transformation:** an AI assistant read each page and wrote a **short same-language paraphrase** (15–35 words) that keeps
  only details the author actually wrote, and **removes the place name, town names and other revealing proper names**
  (`transformation_type = assistant_paraphrase_name_masked`). No full posts are redistributed and no translation was done:
  a Hindi page yields a Hindi query. Discover and Twin records paraphrase the original poster's request. Their acceptable
  answers are the places **recommended in the replies** (`community_recommended`), resolved against the index.
- These are therefore **not first-hand user queries**. They are realistic memories and requests rewritten by a model.
  `query_origin = web_sourced` is reported separately and is never mixed with volunteer data.
- **Labels are provisional** (`annotation_status = provisional_assistant_annotation`) until a human checks them.
- **Leakage check** (deterministic): character 6-gram containment of each query in every indexed text and source excerpt,
  plus longest common substring. Max containment 0.217. 0 records flagged (threshold 0.5 or ≥40 shared characters).
- **Splits:** grouped by source page **and** by target destination (union-find), so the same page or town never spans two
  splits. Balanced deterministically by SHA-256 order: dev 20, validation 12, test 26.
- **Index status** is re-resolved against the CURRENT index at build time. Against index v20261216T164408Z, of 40 Recall
  records 13 targets are searchable (+1 only through its town record), 21 are absent from the dataset, 4 are browse-only
  and 1 is out of coverage (Gujarat). Absent targets are **coverage
  diagnostics**. They are evaluated as no-match cases and are never added to the index by hand.
- **Gaps:** no Hinglish/romanised-Hindi records were found, only 1 Tamil and 5 English records, only 13 Discover records
  (target 15–25) and 5 Twin records (target 10–15).

## Coverage vs retrieval accuracy (added 16 Dec, 23:00 IST)
Every report now has a `coverage_aware` block and Hit@20:
- **answerable**: the place really exists inside the 8 covered states, whether it is searchable, browse-only or missing from the dataset. Out-of-coverage and no-valid-answer records are excluded.
- **coverage** = share of answerable queries whose target is searchable now.
- **conditional_on_searchable**: Hit@k / MRR only over queries whose target is searchable. This is retrieval quality.
- **end_to_end**: Hit@k over all answerable queries, where a missing target counts as a miss. This is what a user experiences.

Since 16 Dec 23:00 IST the evaluator also applies the **product's default filters**: Kind = places + towns, which every
UI mode sends unless the user changes it. `--no-product-defaults` reproduces the earlier reports.

**Baseline** (index v20261216T164408Z, web v1 records, product defaults; `results/BASELINE_web_v20261216T164408Z_productdefaults.json`):

| | answerable | coverage | conditional Hit@1 / @5 / @10 / @20 | end-to-end Hit@1 / @5 / @10 / @20 |
|---|---|---|---|---|
| all modes, all splits | 54 | 0.444 | 0.125 / 0.292 / 0.333 / 0.458 | 0.056 / 0.130 / 0.148 / 0.204 |

## Failure analysis of web Recall queries (`web_sourced/failure_analysis_v1.json`)
Every web Recall query whose target was not in the top 5 (38 of 40, baseline index) was assigned one primary cause. Missing
and browse-only causes follow by rule from the index status. Causes for searchable targets are manual, provisional
judgements by the assistant, with a written reason for each (`failure_analysis.py`).

| primary cause | n |
|---|---|
| missing destination (not in the dataset) | 21 |
| browse-only destination (in the dataset, not searchable) | 5 |
| insufficient source description (the remembered details are not in the embedded text) | 5 |
| incorrect or ambiguous ground truth (several places fit equally) | 4 |
| generic record dominating | 1 |
| language understanding failure | 1 |
| out of coverage (another state) | 1 |

Generic "hub" listings appear in the top 10 of 23 of the 38 failures, mostly as a secondary cause. **Coverage, not
ranking, is the main limit**, followed by descriptions that lack the physical details people remember. The analysis read all
splits, but it only selects which *class* of source-wide fix to try. Each fix is accepted or rejected on dev metrics, and
no query text or target-specific content is ever added to the index.

## web_v1.1 additions
Added 14 Tamil Recall records, paraphrased from a public first-person Tamil travel series
(Jeyamohan, "அருகர்களின் பாதை", parts 1–5; URLs in `source_manifest.csv`). The v1 splits are **frozen**
(`splits_frozen_v1.json`), so dev decisions already taken stay valid. New records were split by the same grouped
procedure. **Hinglish:** no naturally written Hinglish travel text was found on sites we could read. Reddit, Quora and
IndiaMike, where it is common, block automated reading. Hinglish therefore remains unmeasured on web-sourced data.

## Param 2 capability experiments (17 Dec; full report: `docs/param2_capability_evaluation.md`)
Every configuration choice was fixed on **dev** and committed before **held-out** (validation + test) queries were
scored. Files:

| File | What |
|---|---|
| `param2/endpoint_probe.json` | documented `instruction` and `dimensions` fields: applied / exact |
| `param2/instruction_experiment_{dev,heldout}.json` | query instruction A/B (adopted) |
| `context_length_results.json` | 2048-token limit; silent truncation beyond it; chars/token per script |
| `needle_results.json`, `needle_heatmap.svg` | synthetic needle-in-a-haystack, 5 query languages |
| `description_length_ablation.json` (dev), `description_length_ablation_heldout.json`, `description_decision_frozen.json` | description length pilot |
| `dimension_ablation.json` | 2048/1024/512/256 from cached vectors (no model calls) |
| `long_memory_results.json` | synthetic short vs detailed memory diagnostic |

Coverage-aware web results with the instruction (68 answerable queries; production index vs the 1,906-place expansion
candidate built with the old short descriptions):

| Index | Coverage | Searchable Hit@5 | Searchable MRR | End-to-end Hit@5 | End-to-end MRR |
|---|---|---|---|---|---|
| production v20261216T164408Z | 0.397 | 0.370 | 0.263 | 0.147 | 0.104 |
| expansion v20261216T173513Z (short text) | 0.515 | 0.257 | 0.205 | 0.132 | 0.105 |

The expansion candidate raised coverage but not end-to-end accuracy, so it was **not activated**. The newly covered
places had thin or history-only text, which is what the description pilot addresses.

**Activated 17 Dec, 12:10 IST: `v20261217T063519Z`** (2,129 places, ~1,024-token descriptions). End-to-end web results
improved:
- Coverage 0.559; Hit@5 0.162, Hit@20 0.221, MRR 0.108.
- Seed test MRR 0.342 → 0.533.

Regressions and all numbers: `index_decision_v20261217T063519Z.json` and `docs/param2_capability_evaluation.md` §5.

## Running
```bash
.venv/bin/python evaluation/web_sourced/build_web_eval.py                     # rebuild records, manifest, leakage report
.venv/bin/python scripts/evaluate.py --queries evaluation/web_sourced/queries_web_v1.jsonl --refine-sim --calibrate
.venv/bin/python scripts/evaluate.py --refine-sim --calibrate                  # seed set
.venv/bin/python -m scripts.experiments --queries evaluation/web_sourced/queries_web_v1.jsonl --split dev   # A/B/C/D/K variants
```
Reports: `results/report_*.json` and `results/experiments_*.json`, aggregate only. Per-query details stay in
`evaluation/private/` (git-ignored). Twin uses the stored vector of the reference place, so it makes no model call.
Discover and Twin apply the record's state constraint as a filter.

## Results (index v20261216T164408Z, 1,260 searchable places; 16 Dec 2026, 22:15 IST)
Decisions were made on **dev splits only**. Validation and test are reported after those decisions. The dev numbers are
tuned and must not be read as the headline.

**Web-sourced set, Param 2 direct cosine (in-corpus records only):**

| split | n | Hit@1 | Hit@5 | Hit@10 | MRR |
|---|---|---|---|---|---|
| dev (decisions made here) | 10 | 0.000 | 0.300 | 0.300 | 0.153 |
| validation | 3 | 0.000 | 0.000 | 0.000 | 0.008 |
| **test** | **11** | **0.273** | **0.364** | **0.455** | **0.317** |

By mode, all splits: Recall n=14, Hit@5 0.143, MRR 0.104 · Discover n=6, Hit@5 0.333 · Twin n=4, Hit@1 0.50, Hit@5 0.75.
The keyword baseline scores 0, because most queries are in Hindi or Marathi and all documents are in English.

**Seed set (team-written), Param 2:** dev n=13 Hit@5 0.769, MRR 0.493 · **test n=17 Hit@5 0.294, MRR 0.184**.

**Honest reading:** on realistic web-derived memories, the exact place is in the top 5 for about one query in seven
(Recall). Twin and Discover do better. Half of the remembered places are not in the dataset at all, so coverage, not
ranking, is the main limit.

### Experiments (dev only; the raw `results/experiments_dev_*.json` files were removed on 17 Dec and remain in git history)
| Variant | seed dev MRR | web dev MRR | Decision |
|---|---|---|---|
| A baseline text | 0.430 | 0.032 | — |
| B improved text, **no** OSM sentence | 0.427 | 0.049 | **adopted** (≥ C on both; OSM refreshes no longer force re-embedding) |
| C improved text + OSM sentence | 0.422 | 0.041 | ablation |
| D1 drop approximate position without Wikidata identity | 0.487 | 0.057 | **adopted** (2 web-dev targets become unsearchable) |
| D2 drop no-Wikidata/Wikipedia and short texts | 0.451 | 0.016 | rejected |
| D3 = D1 + D2 | 0.497 | 0.030 | rejected (loses 4 web-dev targets) |
| K Kind = places + towns | 0.423 | 0.068 | **adopted as a visible default filter** (no target lost) |

### Recall pool size (simulated truthful strict answers; clearly labelled)
Target inclusion in the pool (dev splits): web 0.25 / 0.50 / 0.88, seed 0.92 / 0.92 / 1.00 for pools of 50 / 100 / 200, so
the **default is 200**. Strict answers rarely shrink the pool: verified "No" facts are sparse because they are conservative,
so refinement mostly shows evidence rather than eliminating candidates.

### No-match calibration
Not calibrated: the dev splits have too few correct top-1 in-corpus queries (seed 3, web 0; at least 5 are needed). The UI
therefore says **"Possible candidates. We cannot reliably identify the exact place from the available evidence."** It never
claims a strong match. FAR/FRR are not reported because no threshold was frozen.

**Older raw reports.** Reports from index versions before `v20261217T063519Z` (16 Dec runs, the first 17 Dec seed runs) and the
dev-experiment JSONs were removed from the working tree on 17 Dec to keep the repository small. The numbers quoted from them
in the docs (for example the seed Hit@1 0.500 → 0.433 change) can be checked in the git history before the cleanup commit.
