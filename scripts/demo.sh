#!/usr/bin/env bash
set -euo pipefail

# The random project owns its volume and publishes a random loopback port.
project="equip-demo-$(python3 -c 'import uuid; print(uuid.uuid4().hex)')"
export EQUIP_POSTGRES_PORT=0
compose=(docker compose -f docker-compose.yml -p "$project")
cleanup() {
    status=$?
    trap - EXIT
    "${compose[@]}" down --volumes || exit 1
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
"${compose[@]}" up -d --wait --wait-timeout 90 postgres
address=$("${compose[@]}" port postgres 5432)
[[ "$address" =~ ^127\.0\.0\.1:[0-9]+$ ]]
export DATABASE_URL="postgresql://equip@${address}/equip"
# psql runs in the service container; only the checked-in schema enters it.
cat migrations/001_init.sql migrations/002_auth.sql |
    "${compose[@]}" exec -T postgres psql -X -1 -v ON_ERROR_STOP=1 -U equip -d equip -f -
uv run --frozen python -m equip.ingest --write-postgres data
uv run --frozen python scripts/demo.py
