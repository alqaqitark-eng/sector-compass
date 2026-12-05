#!/usr/bin/env bash
# Runs the pipeline and copies the data next to the static page (web/data).
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a
python3 pipeline/fetch_snapshot.py
python3 pipeline/weekly_note.py > /dev/null
mkdir -p web/data
cp data/latest.json data/history.json data/note.json web/data/
echo "site ready in web/ - serve it with: python3 -m http.server -d web 8080"
