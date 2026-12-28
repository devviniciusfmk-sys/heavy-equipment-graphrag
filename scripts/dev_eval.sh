#!/usr/bin/env bash
set -euo pipefail

# Keep earlier evidence and point report to this attempt, even if the gate fails.
mkdir -p artifacts/dev
run=$(mktemp -d artifacts/dev/run-XXXXXXXX)
ln -s "$(basename "$run")" "$run/latest-link"
mv -Tf "$run/latest-link" artifacts/dev/latest
echo "Development measurements: $run/results.json"
uv run --offline --frozen python -m evals.run --factory equip.integration:from_corpus \
    --split dev --out "$run/results.json"
