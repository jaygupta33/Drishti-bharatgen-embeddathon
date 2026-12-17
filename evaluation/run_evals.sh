#!/usr/bin/env bash
# Re-run Drishti's evaluation. Needs the built database and index (see README "Run it").
#   bash evaluation/run_evals.sh            checks that make NO model calls, then redraws the charts
#   bash evaluation/run_evals.sh --api      also re-runs the test queries through Param 2 (needs PARAM2_API_KEY in .env)
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python

echo "== Index integrity (no model calls) -> evaluation/index_integrity_results.json"
$PY evaluation/index_integrity.py

echo "== Drishti vs BM25 / TF-IDF / fuzzy / regex on the mixed set (no new model calls) -> evaluation/baseline_comparison.json"
$PY -m scripts.experiments.baselines_compare || echo "   skipped: cached query vectors are git-ignored (evaluation/private/); run with --api first"

if [[ "${1:-}" == "--api" ]]; then
  echo "== 32 Mumbai test queries, Drishti vs keyword (32 Param 2 calls) -> evaluation/test_queries_results.json"
  $PY evaluation/run_test_queries.py
  echo "== All 22 languages, Drishti vs keyword (230 Param 2 calls) -> evaluation/languages22/eval_results.json"
  $PY scripts/experiments/languages22_eval.py
fi
echo "== Charts -> evaluation/charts/*.svg"
$PY evaluation/make_charts.py
echo "done"
