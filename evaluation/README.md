# Evaluation

Every number comes from real retrieval runs with direct cosine, the production ranking. Nothing here is fabricated or
tuned on test data.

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

### Experiments (dev only; `results/experiments_dev_*.json`)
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
