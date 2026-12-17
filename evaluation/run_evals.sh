#!/usr/bin/env bash
# Re-run Drishti's evaluation. Needs the built database and index (see README "Run it").
#   bash evaluation/run_evals.sh            checks that make NO model calls
#   bash evaluation/run_evals.sh --api      also re-runs the searches that call Param 2 (needs PARAM2_API_KEY in .env)
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python

echo "== 1. Index integrity and data sources (no model calls) -> evaluation/index_integrity_results.json"
$PY evaluation/index_integrity.py

echo "== 2. Param 2 vs BM25 / TF-IDF / fuzzy / regex (no new model calls; needs cached query vectors) -> evaluation/baseline_comparison.json"
$PY -m scripts.experiments.baselines_compare || echo "   skipped: cached query vectors are git-ignored (evaluation/private/); run with --api first"

if [[ "${1:-}" == "--api" ]]; then
  echo "== 2b. The 32 Mumbai test queries, Drishti vs keyword -> evaluation/test_queries_results.json"
  $PY evaluation/run_test_queries.py
  echo "== 3. Mumbai pilot benchmark (32 queries) -> evaluation/mumbai/results_<label>.json"
  $PY -m scripts.experiments.mumbai_eval rerun
  echo "== 4. All 22 languages, Param 2 vs keyword (230 queries) -> evaluation/languages22/eval_results.json"
  $PY scripts/experiments/languages22_eval.py
  echo "== 5. Probe queries (beach, dargah) in 23 languages -> evaluation/languages22/results.json"
  $PY scripts/experiments/languages22_probe.py
  echo "== 6. Web-sourced set (paraphrased travel memories) -> evaluation/results/report_*.json"
  $PY scripts/evaluate.py --queries evaluation/web_sourced/queries_web_v1.jsonl
fi
echo "== Charts -> evaluation/charts/*.svg"
$PY evaluation/make_charts.py
echo "done"
