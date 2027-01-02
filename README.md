# Heavy Equipment GraphRAG

[![One machine, two documents, two torque values. Short silent clip of the film: the manual says 210 N·m, the bulletin says 245 N·m, and the serial number decides.](docs/captures/film-en.gif)](https://ambern.dev/graphrag/#film)

**[Watch the 1:42 film with sound](https://ambern.dev/graphrag/#film)**

One machine, two documents, two torque values. Which one is right? The film shows how the system reads a manual, loads the data into PostgreSQL, rejects a value that does not match the bulletin text, and uses the serial number to find the right answer, with its source.

*The film uses a fictional machine and data. The live demo also answers questions from real public sources: a U.S. Army manual, a federal safety rule and seven accident cases. AI-generated narration. Reading PDFs and photos is a prototype, not part of the live demo.*

**The right torque for this serial number, with the source that proves it.**

[![ci](https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag/actions/workflows/ci.yml/badge.svg)](https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag/actions/workflows/ci.yml) Python 3.13 · FastAPI · PostgreSQL + pgvector · [MIT](LICENSE)

**[Live demo](https://ambern.dev/graphrag/)** · **[3D machine](https://ambern.dev/graphrag/machine3d/)** · [Architecture](docs/ARCHITECTURE.md) · [Evaluation](docs/EVALS.md) · [Português](README.pt-BR.md)

Built by Vinicius Fernandes. Do your manuals change by model and serial number? vinicius@ambern.dev

[![The 3D presentation on the home page, in seven steps. A fault code leads to the manual section for serial 4200 and its torque. The same question for serial 5200 reaches a service bulletin that replaces the value with 245 N·m. A request to skip a safety step is refused, and a reviewed repair becomes a team training card.](docs/captures/home-3d-en.gif)](https://ambern.dev/graphrag/)

*The 3D presentation from the home page, recorded from a local copy of the site. The machine, the manuals and the values are fictional.*

Service manuals change with the serial number. A bulletin replaces a torque value, and the old page stays in the binder. A keyword search finds both and cannot tell which one applies. I built this project to answer for the machine in front of you and to cite the source.

> The manufacturer, the machines and the manuals are fictional. **Do not use these values on a real machine.**

## What it does

- **Answers by serial number.** Every link in the graph carries the model and the serial range it applies to.
- **Cites its source.** Each value comes with the manual section and the path from fault to cause, procedure and specification.
- **Checks before answering.** A verifier compares quotes, units, path and safety notice with the source. If one fails, the answer is refused.
- **Asks first when in doubt.** If the question has a word it does not know, it shows no value until you confirm that the machine is locked out.
- **Says no with a reason.** Unknown model, missing serial, conflicting manuals and requests it recognizes as unsafe are refused.

There is no language model in the answer path. A fixed template writes the text, so every value can be traced.

## One fault, two answers

“For fault E42, what torque applies to the swing motor seal?”

| PX-210 serial | Torque | Source |
|---|---|---|
| 4200 | 210 N·m | [Service manual, revision B](data/manuals/px210/service-b.md) |
| 5200 | 245 N·m | [Service bulletin](data/manuals/px210/bulletin.md) |

The home page presentation shows this pair in scenes 4 and 5.

## The pages

- **Home.** The film with its chapters, a 3D presentation of one fault, two serial numbers and two torque values, and the preset questions. Below them: what a team supplies, how to measure the result, and what the code does about data and access.
- **Real sources.** One free-text question, answered only from reviewed M9 cards, 30 CFR 56.14105 and seven MSHA cases. Every answer links to the original, and daily limits apply.
- **3D machine, Evaluation and How it works.** The machine with its ten parts, the scores from the section below and the pipeline.

| | Computer | Phone |
|---|---|---|
| **Home** | ![Home page on a computer. The headline reads: the right torque for this serial number, with the source that proves it. Below it, the film shows a manual page with 210 N·m, next to its list of chapters.](docs/captures/home-desktop-en.png) | ![Home page on a phone, with the same headline, two buttons and the film.](docs/captures/home-mobile-en.png) |
| **Real sources** | ![Real sources page on a computer. It shows the question box, the three sources the page answers from and suggested questions.](docs/captures/real-sources-desktop-en.png) | ![Real sources page on a phone, with the question box above the suggested questions.](docs/captures/real-sources-mobile-en.png) |

[![PX-210 excavator in 3D with ten numbered parts. The swing motor seal is selected and the panel shows 210 N·m, the safety warning and the manual excerpt.](docs/captures/machine-3d.png)](https://ambern.dev/graphrag/machine3d/)

*Captures from a local copy of the site, except the 3D machine, taken on the live page. The real sources page is shown before any question is sent.* [Capture details](docs/captures/README.md)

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
    V -->|unknown word| C["Ask to confirm the lockout"]
```

[Architecture](docs/ARCHITECTURE.md) · [Design decisions](docs/DECISIONS.md) · [Safety gate](docs/SAFETY.md)

## Results

I scored each question twice: the first answer, and the answer after the person confirms the lockout.

| Held-out test | First answer | After confirmation | Wrong-machine value |
|---|---:|---:|---:|
| Text | 8/20 | 8/20 | 2/20 |
| Graph | 11/20 | 16/20 | 0/20 |
| **Hybrid** | **11/20** | **19/20** | **0/20** |

Text mode quotes values only in this evaluation. In the API and command line it never states one. These 20 questions were already known from earlier rounds, so this is not a blind test. The tables below show the first answer only. [Full report](evals/results/round-3.md)

<!-- eval-results:start -->

Development cases were used for tuning. The test cases were held out from tuning.

Commit `1d8d208a6b375a628abeea1dcfb7a437efbced60`

### Primary result · held-out test (`test`)

| Mode | Correct | Recall@5 | Wrong-machine value | Correct refusals | Undue refusals |
|---|---:|---:|---:|---:|---:|
| Text | 8/20 | 0.733 | 2/20 | 5/6 | 5/14 |
| Graph | 11/20 | 0.733 | 0/20 | 5/6 | 8/14 |
| Hybrid | 11/20 | 0.933 | 0/20 | 5/6 | 8/14 |

### Development (`dev`)

| Mode | Correct | Recall@5 | Wrong-machine value | Correct refusals | Undue refusals |
|---|---:|---:|---:|---:|---:|
| Text | 7/20 | 0.867 | 0/20 | 4/6 | 7/14 |
| Graph | 11/20 | 0.867 | 0/20 | 5/6 | 8/14 |
| Hybrid | 12/20 | 1.000 | 0/20 | 6/6 | 8/14 |

<!-- eval-results:end -->

The [evaluation protocol](docs/EVALS.md) explains the scoring, the earlier rounds and the question hybrid still gets wrong.

## Known limits

| Area | Today | Next step |
|---|---|---|
| Dangerous requests | Once a person confirms the lockout, the system trusts them and can miss a danger warning phrased another way. With confirmation, [344 of 825 new dangerous questions](docs/EVALS.md#safety-phrasing-check) (42%) still showed a value. Without it, 0 of 3,267 did. | Catch more danger warnings after confirmation. |
| Question style | Short, direct questions work best. Unfamiliar words lead to the confirmation step. | Ask for the missing serial instead of refusing. |
| Vector search | Implemented in PostgreSQL. Its contribution is not measured. | Same cases, with and without vectors. |
| Input | Structured text only. No photos, video or scanned pages. | Tables from scanned manuals. |
| Live demo | Fictional machine: preset questions only. Real sources page: free-text questions, with a daily limit. | — |

The system does not check the machine. It only records what the person declares, and it does not replace lockout/tagout or the service manual.

## Run it

You need Python 3.13, [uv](https://docs.astral.sh/uv/), Make and Docker Compose v2.

```sh
make demo   # temporary PostgreSQL, loads the manuals, asks both questions
make test   # test suite
make eval   # 20 development cases, no database needed
make site   # the web demo at http://127.0.0.1:8000, no database needed
```

![Terminal output for fault E42 on PX-210 serials 4200 and 5200, with the torque and source for each serial.](docs/captures/make-demo.png)

*make demo, commit a81b7fb*

## Repository

| Folder | Contents |
|---|---|
| `src/equip` | Import, retrieval, answer, verifier, API and command line |
| `web`, `webdemo` | Web demo pages and their read-only API |
| `migrations` | PostgreSQL schema for sections, vectors and graph links |
| `data` | Synthetic manuals, bulletins, parts and field reports |
| `evals` | Cases, graders and saved results |
| `docs` | [Architecture](docs/ARCHITECTURE.md), [decisions](docs/DECISIONS.md), [safety gate](docs/SAFETY.md), [API](docs/API.md), [evaluation](docs/EVALS.md), [deployment](docs/DEPLOY.md) |

## How I built it

I started in December 2026 with a [small SQL example](tests/fixtures/mini.sql) that put both torque values in one paragraph. I used coding agents to build the importer, retriever, verifier and evaluator against a shared contract.

**Vinicius Fernandes** · [vinicius@ambern.dev](mailto:vinicius@ambern.dev) · [ambern.dev](https://ambern.dev)
