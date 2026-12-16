#!/usr/bin/env bash
# Full data pipeline: fetch -> normalize -> merge -> enrich -> audit -> embed.
# Each step is resumable (raw responses cached under data/raw/). Run AFTER the official start time.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
STATES="${STATES:-Maharashtra,Rajasthan,Kerala,Himachal Pradesh,Tamil Nadu,Goa,Karnataka,Uttarakhand}"
PER_STATE="${PER_STATE:-40}"  # the 16 Dec build used 40 destination pages per state
( cd scripts/ingest
  ../../$PY wikidata.py discover
  ../../$PY wikivoyage.py select --states "$STATES" --per-state "$PER_STATE"
  ../../$PY wikivoyage.py fetch
  ../../$PY wikivoyage.py parse
  ../../$PY wikidata.py entities )
$PY scripts/build_places.py --points
( cd scripts/ingest
  ../../$PY osm.py ${OSM_LIMIT:+--limit-cells $OSM_LIMIT}
  ../../$PY wikipedia.py
  ../../$PY commons.py )
$PY scripts/build_places.py
$PY scripts/audit.py
echo "Now embed: $PY scripts/build_index.py [--limit N]"
