#!/usr/bin/env bash
set -euo pipefail

# Keep earlier evidence and point report to this attempt, even if the gate fails.
mkdir -p artifacts/dev
run=$(mktemp -d artifacts/dev/run-XXXXXXXX)
ln -s "$(basename "$run")" "$run/latest-link"
python3 -c 'import os, sys; os.replace(sys.argv[1], "artifacts/dev/latest")' "$run/latest-link"
echo "Development measurements: $run/results.json"
factory=equip.integration:from_corpus
if [[ -n "${DATABASE_URL:-}" ]]; then
    factory=equip.integration:from_postgres
fi
echo "Retriever factory: $factory"
uv run --offline --frozen python -m evals.run --factory "$factory" \
    --split dev --benchmark --out "$run/results.json"
