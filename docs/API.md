# Ask the local API

The manuals and values are synthetic. Never use them on real equipment.
The standalone service reads the PostgreSQL graph and builds verified answers with
the same template as the demo. It needs no model key.

## Start a local database

Use Bash, Docker Compose and uv from the repository root. The Compose database
trusts local connections. Use a private development machine and keep both services
on loopback. The first run can download the image and Python dependencies.

If you already loaded the complete corpus, set `DATABASE_URL` in both terminals
and skip setup. Otherwise, use a new Compose project with an empty volume. The
migrations run once. Ingestion replaces the manual corpus in the target database.
The temporary database from `make demo` disappears when that command exits.

```bash
set -eo pipefail
export EQUIP_POSTGRES_PORT=5432
export DATABASE_URL="postgresql://equip@127.0.0.1:${EQUIP_POSTGRES_PORT}/equip"
docker compose -p equip-api up -d --wait postgres
cat migrations/001_init.sql migrations/002_auth.sql |
  docker compose -p equip-api exec -T postgres psql -X -1 -v ON_ERROR_STOP=1 -U equip -d equip -f -
uv run --frozen python -m equip.ingest --write-postgres data
```

## Terminal 1

Keep this process running in the setup shell. If you change the database port,
use the same URL in terminal 2. Without `DATABASE_URL` the API defaults to the
local Compose database on port 5432.

```bash
uv run --frozen uvicorn equip.api.standalone:app --host 127.0.0.1 --port 8000
```

## Terminal 2

Check the connection, then issue a technician token. The database stores only its
SHA-256 digest. A technician can read public and dealer manuals. Keep shell tracing
off, capture the token directly and never copy it into a file or log.

```bash
set -e
set +x
export DATABASE_URL="postgresql://equip@127.0.0.1:5432/equip"
export EQUIP_API_URL="http://127.0.0.1:8000"
curl -fsS "$EQUIP_API_URL/health"
EQUIP_TOKEN="$(uv run --frozen python -m scripts.api_token create)"
export EQUIP_TOKEN
uv run --frozen equip ask 'What is the swing motor seal torque?' --model PX-210 --serial 5200
```

The CLI sends the token as a Bearer credential to `POST /v1/ask`. Check for the
safety warning, **245 N·m** and a quotation from the current bulletin. With serial
4200 the cited value should be **210 N·m**. Add `--json` for the structured
answer. A missing or revoked token returns HTTP 401. A healthy database connection
alone does not mean the manuals have been loaded.

## Confirm the lockout

If a question has a word the system does not know, the first answer has no value.
Its `status` is `refused` and its `refusal` is `needs_lockout_confirmation`.

```bash
uv run --frozen equip ask 'Which current part goes with the repair for a slow swing?' --model PX-210 --serial 4200
```

After the machine is shut down, locked out and depressurised, ask again with the
confirmation. The answer now names part **PX-7731-C**.

```bash
uv run --frozen equip ask 'Which current part goes with the repair for a slow swing?' --model PX-210 --serial 4200 --lockout-confirmed
```

Over HTTP, send the same question with `lockout_confirmed` set to `true`:

```bash
curl -fsS "$EQUIP_API_URL/v1/ask" -H "Authorization: Bearer $EQUIP_TOKEN" -H 'Content-Type: application/json' \
  -d '{"question": "Which current part goes with the repair for a slow swing?", "machine": {"model": "PX-210", "serial": 4200}, "lockout_confirmed": true}'
```

The field is false by default and applies to one question. The string `"true"` and
the number `1` return HTTP 422. The system does not check the machine. See
[what the gate misses](SAFETY.md#what-it-misses).

## Clean up

Revoke the token in terminal 2 before closing it. Stop Uvicorn with Ctrl+C in
terminal 1. To stop the example database and keep its volume, run
`docker compose -p equip-api stop postgres`.

```bash
uv run --frozen python -m scripts.api_token revoke
unset EQUIP_TOKEN
```
