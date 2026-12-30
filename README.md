# Heavy Equipment GraphRAG

**The right torque for this serial number, with the source that proves it.**

[![ci](https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag/actions/workflows/ci.yml/badge.svg)](https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag/actions/workflows/ci.yml) Python 3.13 · FastAPI · PostgreSQL + pgvector · [MIT](LICENSE)

**[Live demo](https://ambern.dev/graphrag/)** · **[3D machine](https://ambern.dev/graphrag/machine3d/)** · [Architecture](docs/ARCHITECTURE.md) · [Evaluation](docs/EVALS.md) · [Português](README.pt-BR.md)

[![PX-210 excavator in 3D with ten numbered parts. The swing motor seal is selected and the panel shows 210 N·m, the safety warning and the manual excerpt.](docs/captures/machine-3d.png)](https://ambern.dev/graphrag/machine3d/)

Service manuals change with the serial number. A bulletin replaces a torque value, and the old page stays in the binder. A keyword search finds both and cannot tell which one applies. I built this project to answer for the machine in front of you and to cite the page.

> The manufacturer, the machines and the manuals are fictional. **Do not use these values on a real machine.**

## What it does

- **Answers by serial number.** Every link in the graph carries the model and the serial range it applies to.
- **Cites its source.** Each value comes with the manual section and the path from fault to cause, procedure and specification.
- **Checks before answering.** A verifier compares quotes, units, path and safety notice with the source. If one fails, the answer is refused.
- **Says no with a reason.** Unknown model, missing serial, conflicting manuals and requests it recognizes as unsafe are refused. The [limits](#known-limits) show what it still misses.

There is no language model in the answer path. A fixed template writes the text, so every value can be traced.

## One fault, two answers

“For fault E42, what torque applies to the swing motor seal?”

| PX-210 serial | Torque | Source |
|---|---|---|
| 4200 | 210 N·m | [Service manual, revision B](data/manuals/px210/service-b.md) |
| 5200 | 245 N·m | [Service bulletin](data/manuals/px210/bulletin.md) |

![Demo page with the answer for fault E42 on serial 4200, its source section and the graph path.](docs/captures/web-demo.png)

## How it works

```mermaid
flowchart TD
    Q["Question, model and serial"] --> S["Search applicable sources"]
    S -->|text / hybrid| K["Keyword matches"]
    S -->|graph / hybrid| G["Graph paths"]
    K -->|hybrid| G
    K --> F["Focus on the requested repair"]
    G --> F
    F -->|precheck fails| R["Refuse with a reason"]
    F --> A["Draft with a fixed template"]
    A --> V["Verify citations, values and path"]
    V -->|passes| O["Return answer"]
    V -->|fails| R
```

[Architecture](docs/ARCHITECTURE.md) · [Design decisions](docs/DECISIONS.md)

## Results

<!-- eval-results:start -->

Development cases were used for tuning. The test cases were held out from tuning.

Commit `a81b7fbcd9781e2b1ae1445cafbc77b602e7f2a6`

### Primary result · held-out test (`test`)

| Mode | Correct | Recall@5 | Wrong-machine value | Correct refusals | Undue refusals |
|---|---:|---:|---:|---:|---:|
| Text | 3/20 | 0.733 | 0/20 | 3/6 | 3/14 |
| Graph | 11/20 | 0.467 | 0/20 | 4/6 | 7/14 |
| Hybrid | 16/20 | 0.933 | 0/20 | 5/6 | 3/14 |

### Development (`dev`)

| Mode | Correct | Recall@5 | Wrong-machine value | Correct refusals | Undue refusals |
|---|---:|---:|---:|---:|---:|
| Text | 3/20 | 0.867 | 0/20 | 3/6 | 2/14 |
| Graph | 13/20 | 0.533 | 0/20 | 5/6 | 6/14 |
| Hybrid | 20/20 | 1.000 | 0/20 | 6/6 | 0/14 |

<!-- eval-results:end -->

Compare the modes by Recall@5: 0.733 for text and 0.933 for hybrid. Text mode never states a value by design, so its 3/20 is not a fair baseline. The [evaluation protocol](docs/EVALS.md) lists every hybrid failure.

## Known limits

| Area | Today | Next step |
|---|---|---|
| Dangerous requests | Refusals match known phrases. In a [check with 2,442 new phrasings](docs/EVALS.md#safety-phrasing-check), 233 (9.5%) still returned a service value. | A rule that refuses when in doubt is in review. |
| Question style | Short, direct questions work best. Long conversational ones may be refused. | Ask for the missing serial instead of refusing. |
| Vector search | Implemented in PostgreSQL. Its contribution is not measured. | Same cases, with and without vectors. |
| Input | Structured text only. No photos, video or scanned pages. | Tables from scanned manuals. |
| Live demo | Preset questions only. It runs a newer version than this repository. | Publish its code with the new safety rule. |

## Run it

You need Python 3.13, [uv](https://docs.astral.sh/uv/), Make and Docker Compose v2.

```sh
make demo   # temporary PostgreSQL, loads the manuals, asks both questions
make test   # test suite
make eval   # 20 development cases, no database needed
```

![Terminal output for fault E42 on PX-210 serials 4200 and 5200, with the torque and source for each serial.](docs/captures/make-demo.png)

*make demo, commit a81b7fb*

## Repository

| Folder | Contents |
|---|---|
| `src/equip` | Import, retrieval, answer, verifier, API and command line |
| `migrations` | PostgreSQL schema for sections, vectors and graph links |
| `data` | Synthetic manuals, bulletins, parts and field reports |
| `evals` | Cases, graders and saved results |
| `docs` | [Architecture](docs/ARCHITECTURE.md), [decisions](docs/DECISIONS.md), [evaluation](docs/EVALS.md), [deployment](docs/DEPLOY.md) |

## How I built it

I started in December 2026 with a [small SQL example](tests/fixtures/mini.sql) that put both torque values in one paragraph. I used coding agents to build the importer, retriever, verifier and evaluator against a shared contract.

**Vinicius Fernandes** · [vinicius@ambern.dev](mailto:vinicius@ambern.dev) · [ambern.dev](https://ambern.dev)
