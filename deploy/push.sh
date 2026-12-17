#!/usr/bin/env bash
# Run LOCALLY: bash deploy/push.sh <host> <key.pem> [user]
# Bundles code + built frontend + a consistent DB snapshot + the live index, copies .env without printing it, runs setup.
set -euo pipefail
HOST=$1; KEY=$2; USER_=${3:-ubuntu}
cd "$(dirname "$0")/.."
STAGE=$(mktemp -d); trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/data/index"
.venv/bin/python -c "
import sqlite3,sys
src=sqlite3.connect('data/pata.sqlite'); dst=sqlite3.connect(sys.argv[1]); src.backup(dst); dst.close(); src.close()" "$STAGE/data/pata.sqlite"
CUR=$(cat data/index/CURRENT); cp data/index/CURRENT "$STAGE/data/index/"; cp -r "data/index/$CUR" "$STAGE/data/index/"
tar -czf "$STAGE/bundle.tgz" --exclude=__pycache__ --exclude=backend/tests backend frontend/dist deploy data/processed/mumbai_boundary.geojson data/processed/mmr_neighbours.geojson -C "$STAGE" data
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new"
scp -q -i "$KEY" "$STAGE/bundle.tgz" "$USER_@$HOST:/tmp/drishti_bundle.tgz"
scp -q -i "$KEY" .env "$USER_@$HOST:/tmp/drishti.env"
$SSH "$USER_@$HOST" 'bash -s' < deploy/setup_server.sh
