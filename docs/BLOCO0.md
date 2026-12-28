# Bloco 0 · contrato

Base local para os blocos A a F. Os arquivos congelados não mudam neste repositório.

## Arquivos

- `migrations/001_init.sql` é cópia byte a byte de `contracts/001_init.sql`. SHA-256 `a63813486b54bb4a62dbfc81945cdf06dbcdf6d342fc8a71f4854c318714e4f8`.
- `src/equip/schemas.py` está na versão 2. SHA-256 `df474d822bc51809e36ef5297ff564a09f42cedee8214b7196b02107c7e8e5d4`. `CONTRACT_VERSION` é `"2"`. A decisão é `decisoes/D-002-contrato-v2.md`. O SQL não mudou.
- `migrations/002_auth.sql` cria `api_tokens` com papel `technician` ou `reviewer`. A coluna é `token_hash` (SHA-256 em hexadecimal minúsculo). O token cru não entra no banco.
- `tests/fixtures/mini.sql` traz 1 máquina (`PX-210`), 10 nós e 9 arestas do fabricante fictício Pampa Ironworks. Toda aresta cita `service-manual-px210#swing-motor-seal`. Torque 210 N·m na faixa `[1,5000)` e 245 N·m na faixa `[5000,)`.

## Versões resolvidas

O lock foi gerado com uv 0.13.15 e CPython 3.13.18. O arquivo é `uv.lock` (63 pacotes). Não inventar versão: o número abaixo é o que o lock gravou.

| Pacote | Versão no uv.lock |
|---|---|
| fastapi | 0.169.1 |
| starlette | 1.11.2 |
| psycopg | 3.3.11 |
| psycopg-binary | 3.3.11 |
| pgvector | 0.5.1 |
| fastembed | 0.10.0 |
| onnxruntime | 1.32.0 |
| numpy | 2.5.5 |
| pydantic | 2.14.4 |
| pydantic-core | 2.50.5 |
| typer | 0.30.2 |
| ruff | 0.17.8 |
| mypy | 2.5.0 |
| pytest | 9.2.0 |
| hatchling | 1.33.0 |

Imagem escrita no compose, e não baixada: `pgvector/pgvector:1.0.0-pg18` (PostgreSQL 18 com pgvector). A tag existia no Docker Hub em 28/12/2026. O compose não guarda senha: o acesso local é `trust`, só em `127.0.0.1:5432`.

Ações de CI conferidas no GitHub: `actions/checkout@v7`, `astral-sh/setup-uv@v10.4.2`, `gitleaks/gitleaks-action@v3`. Conta de organização no GitHub pode exigir `GITLEAKS_LICENSE` depois. Essa chave não está no repositório.

## Comandos

Sem chave e sem nuvem:

```bash
uv sync --frozen --all-groups
make lint
make test
make demo
make eval
make report
```

`make demo`, `make eval` e `make report` só imprimem que o bloco dono ainda não chegou. `make lint` roda ruff e mypy strict. `make test` roda pytest. Nesta fase o pytest não sobe o Postgres.

Não rode `docker compose up` na VPS nesta fase. O disco está no piso e a imagem não deve ser baixada aqui.

## Onde cada bloco encaixa

Ninguém edita `migrations/001_init.sql`. Mudança de `src/equip/schemas.py` só pela decisão em `decisoes/D-002-contrato-v2.md`.

| Bloco | Pasta deste repo | Usa daqui | Não mexe |
|---|---|---|---|
| A · Dados e grafo | `data/`, `src/equip/ingest/`, `scripts/check_data.py` | `001_init.sql` e os modelos | contrato congelado |
| B · Retrieval | `src/equip/retrieval/` (`normalize`, `route`, `text`, `graph`, `fuse`) | `mini.sql`, `expand_graph`, protocolo `Retriever` | `src/equip/answer/` |
| C · Resposta | `src/equip/answer/` (`template`, `verify`, `confidence`, `refusal`) | `Evidence`, `Answer`, protocolo `Composer` | retrieval |
| D · Evals | `evals/`, `scripts/check_cases.py` | `EvalCase`. `Retriever` falso | não lê `src/equip/retrieval/` |
| E · API e auth | `src/equip/api/`, `cli.py`, `feedback/` | `002_auth.sql`. Rotas `POST /v1/ask`, `GET /v1/sections/{id}`, `POST /v1/field-reports`, `POST /v1/field-reports/{id}/review`, `GET /health` | hash do token; seção sem permissão responde 404 |
| F · Docs e tela | `README.md`, `README.pt-BR.md`, `docs/`, `docs/site/index.html` | comandos `make` | não reescreve o contrato |

Papéis da API, para o bloco E: técnico vê `public` e `dealer`. Revisor vê também `internal`. O banco continua só com o hash.

CLI prevista, ainda não implementada: `equip ask "..." --model PX-210 --serial 5200 [--mode text|graph|hybrid] [--json]`.

## O que ficou de fora

- Retrieval, ingestão, resposta, evals, API e a tela. São os blocos A a F.
- Postgres de verdade. O compose está escrito e não foi executado.
- Serviço de Postgres no CI. O pytest deste bloco não precisa de banco.
- README de produto. O bloco F substitui o README semente.
- Remoto, push, pull request e publicação.
