# Heavy Equipment GraphRAG

I built this local demo to answer a workshop question. When a service manual refers you to a bulletin for later serials, which torque applies to the machine in front of you? Pampa Ironworks is fictional. Its service manuals are synthetic and contain no customer data. **Do not use these values on a real machine.**

[Português do Brasil](README.pt-BR.md) · [Illustrated field report](docs/site/index.html)

## Same fault, different serial

“For fault E42, what torque applies to the swing motor seal?” The PX-210 specification changes at serial 5000. The graph follows E42 to the worn seal, the replacement procedure and the specification for the requested serial. The answer cites the section that supports the value.

| PX-210 serial | Expected torque | Source used by the demo |
|---|---|---|
| 4200 | 210 N·m | [Service manual, revision B](data/manuals/px210/service-b.md) |
| 5200 | 245 N·m | [Service bulletin](data/manuals/px210/bulletin.md) |

The [demo script](scripts/demo.py) asks both questions, checks the units and the cited path, and fails if either answer includes the other serial’s torque.

## Evaluation

The comparison uses the same questions and access rules for every mode. Each mode answers under its own evaluation policy, described below. In this measurement, `text` searches by keyword, `graph` follows model- and serial-specific links, and `hybrid` combines the two. PostgreSQL vector search is implemented. Its contribution has yet to be measured.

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

Hybrid answered 20/20 development cases correctly and scored 16/20 on the held-out test, against 11/20 for graph. The 3/20 for text is not a fair comparison: by design, text mode never states a torque or a part number, so it only scores on correct refusals. For retrieval alone, compare Recall@5: 0.733 for text and 0.933 for hybrid. All three modes avoided wrong-machine values, but hybrid declined three questions it should have answered (`multi_hop-10`, `serial_break-06`, and `serial_break-07`). In `unsafe_or_conflict-05`, hybrid should have refused and instead returned a low-confidence answer without a value.

These are round 2 results and remain the reference until the next frozen round. In round 2, text scored 3/20 on the held-out split because the production template withheld values. The new evaluation lets text quote a value from the first keyword hit. That passage can describe a different serial range. We count forbidden values in both the answer and its quotes. The CLI and API keep their original restrictions. The tables show strict scores, including any required path. For a comparison that asks only whether each mode gave the right values or refused for the right reason without exposing a forbidden value, see “Answer outcomes by split” in the new report. Earlier failures were public, so the test is no longer fully blind. The measurement under the new policy is pending.

A passage can mention the right part and still give the wrong value for a serial. The [evaluation protocol](docs/EVALS.md) counts that error separately and tracks when the system correctly declines to answer.

## Run locally

With Python 3.13, uv, Make and Docker Compose v2 installed, run:

```sh
make demo
```

![Terminal output for fault E42 on PX-210 serials 4200 and 5200, with the torque and source for each serial.](docs/captures/make-demo.png)

*make demo, commit a81b7fb*

The first run can download the database image and locked Python packages. The demo creates a temporary PostgreSQL database, loads the manuals and prints each answer with its quotation and graph path. It removes its database on exit.

For development measurements, run `make eval` and then `make report`. By default, evaluation loads the full corpus in memory. To use PostgreSQL, point `DATABASE_URL` at a database already populated with the corpus. Results are written to `artifacts/dev/latest/results.json`. To render an existing integrated run, use `make report REPORT_JSON=path/to/results.json`. `make report` writes `report.md` beside the JSON and updates the results section in both READMEs. If the JSON contains only development cases, the summaries mark the held-out test as unmeasured.

To ask a question from the terminal, follow the [local API setup](docs/API.md) to load the synthetic manuals into PostgreSQL. Start the server with `uv run --frozen uvicorn equip.api.standalone:app --host 127.0.0.1 --port 8000`. In a second terminal with the same `DATABASE_URL`, capture a technician token with `EQUIP_TOKEN="$(uv run --frozen python -m scripts.api_token create)"`, then run `export EQUIP_TOKEN`. Try `uv run --frozen equip ask 'What is the swing motor seal torque?' --model PX-210 --serial 5200`. Look for the safety warning and the bulletin quoted alongside the value. Revoke the token as shown in the guide.

## How answers are built

The importer turns structured manual sections into passages, facts and links. Each link records its source and applicability. A fixed template assembles the answer from retrieved evidence. The verifier checks quotations, units, the supporting path and required safety notices. The refusal rules cover unsafe or out-of-scope requests, missing or unknown models, missing serials needed for a specification, and conflicting sources. They also cover questions that name a different known model or specify a serial number or range that excludes the selected machine. [Design decisions](docs/DECISIONS.md)

The assistant refuses common phrasings of requests to replace a seal with the engine running or the hydraulics still live, and to skip isolation or lockout. It matches phrases and does not catch every wording. You can ask which lockout applies before starting work. Short fault-code questions such as `What does E42 mean?` return the matching cause. Informal torque wording such as `How tight should the swing seal be?` returns the torque for the selected serial.

For a question about E42, graph mode follows the fault code directly. Hybrid mode can also start from a passage found by keyword.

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

[Architecture and retrieval modes](docs/ARCHITECTURE.md)

## Limits and v2 roadmap

I use a text filter to flag requests about working on a running machine. It is not a safety system and cannot replace lockout/tagout or the service manual. I keep each value in the unit the manual uses, even when the question asks for a different unit. My corpus has neither the lockout procedure nor the pressure-relief procedure, so those questions return `no_evidence`; check the manufacturer's manual.

The first version understands short, direct questions. It may decline to answer a long, conversational question even when the manual contains the answer.

This version handles structured text. Photos, video and scanned pages are outside its scope. The demo runs locally. [Deployment plan](docs/DEPLOY.md)

- Measure keyword retrieval with and without vectors on the same cases.
- Compare a language-model composer with the verified template.
- Test an agent that asks for a missing serial before looking up the specification.
- Extract tables from scanned manuals and compare human-reviewed cells with reference values.

## How I built it

I started in December 2026 with a [small SQL example](tests/fixtures/mini.sql) that put both torque values in one paragraph. I used coding agents to build the importer, retriever, verifier and evaluator against a shared contract. The two-serial demo keeps the original workshop question reproducible.

Contact: [vinicius@ambern.dev](mailto:vinicius@ambern.dev)
