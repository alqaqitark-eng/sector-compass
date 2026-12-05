#!/usr/bin/env bash
# Daily refresh from any always-on machine whose IP is not rate-limited by the public API.
# Pulls, rebuilds the snapshot, runs the tests and pushes docs/data only if the build succeeded.
set -euo pipefail
cd "$(dirname "$0")/.."
git pull -q --rebase --autostash
if python3 -m compass.build && python3 -m unittest discover -s tests -t . -q; then
  git add docs/data
  git diff --cached --quiet || { git commit -q -m "data: snapshot $(date -u +%F)"; git push -q; }
  echo "refresh ok $(date -u +%FT%TZ)"
else
  git checkout -- docs/data 2>/dev/null || true
  echo "refresh failed $(date -u +%FT%TZ); last good snapshot kept" >&2
  exit 1
fi
