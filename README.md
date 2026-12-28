# Heavy Equipment GraphRAG

I built this demo to answer a workshop question: which specification belongs to this machine? Pampa Ironworks is fictional. Its service documents are synthetic and contain no customer data. **Do not use these values on a real machine.**

[Português do Brasil](README.pt-BR.md) · [Field report](docs/site/index.html)

## Follow a question back to the manual

“What torque does the PX-210 manual list for the swing seal?” The fixture links fault E42 to a worn seal, the seal to a replacement procedure, and the procedure to a specification. Both specifications cite the same paragraph. Finding that paragraph alone leaves the question unresolved.

A terminal capture of the answer, quote and graph path is pending the integrated demo. The [recording guide](docs/DEMO.md) identifies what to capture.

| Same question, same model | Torque recorded in the synthetic SQL fixture |
|---|---|
| PX-210, serial 4200 | 210 N·m |
| PX-210, serial 5200 | 245 N·m |

The later range starts at serial 5000. These are input records in the [seed script](tests/fixtures/mini.sql).

## Evaluation

| Comparison | Generated results |
|---|---|
| Text, graph and hybrid on the same cases | Run `make eval` and `make report` to generate the development comparison |

I want to know when retrieval finds the right page but returns a value for the wrong machine. That error gets its own column. The template evaluation covers retrieval, verification and refusal. Language model evaluation is outside its scope. [Evaluation protocol](docs/EVALS.md)

## Run locally

```sh
make demo
```

Install uv, Python 3.13, Make and Docker Compose v2. On the first run, `make demo` can fetch the database image and locked Python dependencies. The demo creates a temporary PostgreSQL database, loads the manuals, asks the same question twice and removes its database on exit. For the 20 development cases, run `make eval` then `make report`. With DATABASE_URL unset, the full-corpus in-memory retriever and the verified composer run offline; the report is saved at `artifacts/dev/latest/report.md`.

## Architecture

The design combines keyword and vector search for passages with a PostgreSQL graph for applicability. Each edge carries a source, a model and a serial range. A template composes a candidate from the evidence. The verifier checks its quotes, units, path and required safety notices before returning an answer. A missing serial or a conflict between current sources calls for a refusal with a reason. [Design decisions](docs/DECISIONS.md)

## Limits

The demo uses structured synthetic manuals. The example covers structured text. Photos, video and scanned documents are outside this phase. Cloud deployment is a [plan](docs/DEPLOY.md).

## How I built it

I started in December 2026 with a synthetic manual and a case where both answers appear on the same page. I used coding agents to develop separate blocks against a shared contract. The next evidence for this demo is a reproducible run on the integrated commit.
