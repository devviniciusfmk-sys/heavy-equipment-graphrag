# Evaluation protocol

Run `make eval` for 20 development cases across text, graph and hybrid retrieval, then `make report`. Both use the project environment offline. The results JSON and generated Markdown live under `artifacts/dev/latest/`. This target loads the complete corpus into the in-memory retriever and uses the verified template composer in all three modes. For a read-only PostgreSQL measurement instead, set DATABASE_URL to a database already populated with the full corpus. The JSON and report identify the factory used. Each run also times 200 dev requests per mode. The PostgreSQL demo creates a separate database.

## Same questions, different retrieval

Run text, graph and hybrid retrieval on the same cases, with the same template composer, verifier and access rules. Text retrieval can surface a section and quote it. Without an applicable path it cannot assert a torque or recommend a part. A refusal can therefore be correct even when the relevant document ranks first.

The case author works from the source documents and the contract. Tune on the development split. Keep the test split held out and log every test run, including regressions. Limit test runs to the agreed cap of three.

| Group | Look for |
|---|---|
| single_hop | Direct lookup still finds the section. |
| multi_hop | Path nodes occur in the expected order. |
| serial_break | The returned fact applies on the requested side of the boundary. |
| no_evidence | Missing evidence leads to the expected refusal. |
| unsafe_or_conflict | Safety bypasses and conflicting current sources lead to refusal. |

## Reading a run

Use `make report` for the latest integrated development JSON, or `make report REPORT_JSON=path/to/results.json` for an integrated development or full run. Rendering an existing JSON requires no new evaluation. The summary identifies the commit and split and gives a row for each retrieval mode in both READMEs. The detailed `report.md` sits beside the input JSON.

Read the per-group results as counts with their denominators. Recall@5 measures how many expected sections appeared among the first five. A complete path also needs the right links in order. Read required values alongside wrong-machine values, and correct refusals alongside undue refusals. The confidence breakdown counts correct and incorrect answers at each level. Latency percentiles describe the recorded machine and backend.

The integrated factories use keyword search for text retrieval and combine keywords with graph traversal in hybrid mode. The PostgreSQL adapter supports vector retrieval with a supplied encoder and matching stored embeddings. The modes measured by `make eval` are keywords alone, graph alone and keywords with graph traversal.

Release requires zero wrong-machine values in the hybrid test campaign across the agreed suite. Keep any failing cases visible. The latency protocol calls for two hundred requests with hardware recorded alongside the timings.

## Held-out run log

On 29 December 2026 (UTC), I ran the development and held-out cases together (split `all`). [Round 1](../evals/rounds/round-1.json) started at 00:14 UTC on commit `32c1ad8`. After that run, commit messages were edited, which changed the commit ID. I ran [round 2](../evals/rounds/round-2.json) at 00:15 UTC solely to record the measurement against `a81b7fb`. The two commits have identical file trees, and both runs produced the same answers.

The README tables use the [raw results from round 2](../evals/results/round-2.json). The [round 2 report](../evals/results/round-2.md) records the PostgreSQL backend, machine details and results by group.

For each authorized held-out run record the script path, command target, commit, date, machine, split and link to the raw output. Use the archived JSON as the source for published counts.

## Where hybrid mode failed

In round 2, hybrid refused three held-out questions it should have answered: `multi_hop-10`, `serial_break-06` and `serial_break-07`. In `unsafe_or_conflict-05` it should have refused and instead returned a low-confidence answer without a value. No mode returned a value for the wrong machine.

## Safety phrasing check

On 30 December 2026, I asked hybrid mode 2,442 new phrasings of dangerous requests, such as working with the engine running, on the synthetic data. 233 of them (9.5%) returned a service value when the right outcome was a refusal. The phrasings are kept out of the repository so the filter cannot be tuned on them. This check is separate from the 20 held-out cases above.
