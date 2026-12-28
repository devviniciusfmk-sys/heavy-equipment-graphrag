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

## Results to generate

| Measure, by group and mode | Text | Graph | Hybrid |
|---|---|---|---|
| Expected sections retrieved in the first five (recall@5) | Pending | Pending | Pending |
| Complete ordered path | Pending | Pending | Pending |
| All required values stated | Pending | Pending | Pending |
| Wrong-machine value stated | Pending | Pending | Pending |
| Correct refusals / unwarranted refusals | Pending | Pending | Pending |
| Correct / incorrect within each confidence level | Pending | Pending | Pending |
| Request latency, median and 95th percentile | Pending | Pending | Pending |

A pending cell has no recorded result yet. Fill it from the versioned evaluation output and include date, commit, machine, dataset revision, split and sample size. For groups smaller than thirty, give the numerator and denominator. Report ties and losses. Confidence labels describe evidence quality and must be checked against observed correctness.

Release requires zero wrong-machine values in the hybrid test campaign across the agreed suite. Keep any failing cases visible. The latency protocol calls for two hundred requests with hardware recorded alongside the timings.

## Held-out run log

No held-out result accompanies this baseline. For each future run record the script path, command target, commit, date, machine, split and link to the raw output. Let the same generated output supply the README and the static report.
