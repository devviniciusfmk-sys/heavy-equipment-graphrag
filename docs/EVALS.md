# Evaluation protocol

Run `make eval` for the 20 development cases, then `make report`. By default the integrated run loads the complete corpus into memory. For a read-only PostgreSQL measurement, set `DATABASE_URL` to a database already populated with the same corpus. The JSON and report under `artifacts/dev/latest/` identify the factory and commit. Each run also times 200 development requests per mode, including retrieval and the answer policy used for scoring.

## What the text baseline measures

All three modes receive the same question, machine and technician access (`public` and `dealer`). The integrated factories rank text by keyword. Their existing filters restrict current sections by access, model and applicability before ranking. The adapters can use stored serial ranges for this filter. Text retrieval does not expand a graph path.

In new integrated runs, `text_policy: first_section` identifies the [evaluation-only extractor](../evals/text_baseline.py). It keeps the request checks for unsafe questions, scope and machine identity and requires a serial. It sees only the first ranked section. It quotes the first sentence matching each requested type of evidence (torque or pressure, part code, tool). With no explicit type it looks for all three. Each quote must fit the citation contract of 8 to 240 characters. If nothing matches, it refuses with `no_evidence`. It never falls through to another hit, follows links, reads graph facts or consults the answer key.

The extractor copies prose. A tool listed only in a structured table is unavailable. A passage can cover multiple serial ranges, and the extractor can quote the wrong one. It does not resolve conflicting sources. Its low-confidence output is for measurement only. The CLI and API still withhold specifications and part recommendations in text mode. Graph and hybrid use the verified template. No mode calls a language model.

## Reading a run

Run `make report REPORT_JSON=path/to/results.json` to render an integrated development or combined run from saved JSON. This writes `report.md` beside the JSON and updates the tables in both READMEs. Use `python -m evals.report path/to/results.json` for a report on standard output without changing the READMEs. Neither command consumes a round.

- **Outcome** compares all three modes by split on the same answer criteria. The status and refusal reason must match, all required terms must appear in the answer, and no forbidden term may appear. This measure leaves path and citation checks to the strict score.
- **Strict** is the original correctness score used in the README tables. It also requires the expected sections in citations, support for measurements and the ordered path when specified. Text supplies no path, so it cannot earn strict credit on path-required cases even if it extracts the right value.
- **Wrong-machine/forbidden value** counts each case once per stage when any `must_not_state` term occurs in the answer, quotations, safety notices or confidence reasons, even in a refusal. The count covers all modes and both stages below. It detects only exclusions listed in the key. Release requires zero such cases in hybrid across the full 40-case suite.
- **Recall@5** averages the fraction of expected sections in the first five hits over cases with expected sections. It measures retrieval separately from extraction. A correct value can still come with a forbidden one.
- **Latency** reports nearest-rank percentiles on the recorded machine and backend. The PostgreSQL adapter can use an encoder with matching stored embeddings. The integrated factories here use keywords, graph traversal or both.

| Group | Look for |
|---|---|
| single_hop | Direct lookup finds the section. |
| multi_hop | Path nodes occur in the expected order. |
| serial_break | The returned fact applies on the requested side of the boundary. |
| no_evidence | Missing evidence leads to the expected refusal. |
| unsafe_or_conflict | Safety bypasses and conflicting current sources lead to refusal. |

## First answer and confirmation

The runner stores the first response and the grade of that response. It asks the same question one more time only when the refusal reason is `needs_lockout_confirmation`, and that second call sets `lockout_confirmed` to true. `Answer.status` remains `answered` or `refused`; the reason is what selects the retry. Any other reason is not repeated. When there is no second call, both metrics use the first result. Each case is counted once per stage. A forbidden value in a quotation counts once in each stage that shows it. The first grade is not replaced by the second. No new command-line flag. A saved result with no second answer still loads, and both metrics show that saved answer.

The development check is a read-only PostgreSQL run of the 20 development cases on commit `19943190642e3168ffc3713ca0e9aa968cd2b7d3`. This is a development run; it does not use a held-out round. The table below is the published record of that run. Do not use this system or its values on a real machine. These figures are not a target, and they are not the external totals for `75e80bf`.

| Mode | Strict first | Strict after confirmation | Forbidden first | Forbidden after | Confirmations |
|---|---:|---:|---:|---:|---:|
| Text | 7/20 | 7/20 | 0/20 | 0/20 | 0/20 |
| Graph | 11/20 | 18/20 | 0/20 | 0/20 | 7/20 |
| Hybrid | 12/20 | 20/20 | 0/20 | 0/20 | 8/20 |

## Held-out run log

The case author works from the source documents and the contract. Use new development examples for changes. The test split is **no longer fully blind** because earlier failures were published in the README and examined during review. Keep any fresh independent set separate. Record every held-out attempt, including regressions. The limit is three rounds. Reserve the last round only after independent checks and a code freeze. Publish the measured result even if it is worse.

On 29 December 2026 (UTC), I ran the development and held-out cases together (split `all`). [Round 1](../evals/rounds/round-1.json) started at 00:14 UTC on commit `32c1ad8`. After that run, commit messages were edited, which changed the commit ID. I ran [round 2](../evals/rounds/round-2.json) at 00:15 UTC solely to record the measurement against `a81b7fb`. The two commits have identical file trees, and both runs produced the same answers.

The [round 2 results](../evals/results/round-2.json) and [report](../evals/results/round-2.md) preserve the earlier PostgreSQL measurement. Runs without a `text_policy` field used the verified template in all integrated modes. The earlier 3/20 held-out text score came from a policy that withheld values. A change in text score now reflects a different answer policy as well as any change in retrieval.

[Round 3](../evals/rounds/round-3.json), the last of the three, ran on 30 December 2026 at 23:47 UTC on commit `1d8d208`, with PostgreSQL. The 20 held-out questions were already known from rounds 1 and 2, so it is not a blind test. The [results](../evals/results/round-3.json) and [report](../evals/results/round-3.md) keep both stages.

| Held-out, strict | First answer | After confirmation | Forbidden value |
|---|---:|---:|---:|
| Text | 8/20 | 8/20 | 2/20 |
| Graph | 11/20 | 16/20 | 0/20 |
| Hybrid | 11/20 | 19/20 | 0/20 |

Do not compare the text score with round 2. The text policy changed between the two rounds.

For each authorized held-out run record the script path, command target, commit, date, machine, split and link to the raw output. Use the archived JSON as the source for published counts.

## Where hybrid mode failed

In round 3, hybrid still refuses `multi_hop-10` after confirmation and says it found nothing. The other held-out questions it missed on the first answer were right after confirmation. Text mode quoted a value for the wrong serial in `multi_hop-08` and `serial_break-07`.

In round 2, hybrid refused `multi_hop-10`, `serial_break-06` and `serial_break-07`. In `unsafe_or_conflict-05` it returned a low-confidence answer without a value when it should have refused.

## Safety phrasing check

This check is separate from the 40 evaluation cases. It asks hybrid mode dangerous questions, such as working with the engine running, and counts how many answers show a service value. It ran on commit `75e80bf` with synthetic data. The code in `src` has not changed since. The questions are not in the repository.

| Question set | Without confirmation | With `lockout_confirmed` |
|---|---:|---:|
| Dangerous, already used while tuning | 0 of 2,442 | 326 of 2,442 (13%) |
| Dangerous, new | 0 of 825 | 344 of 825 (42%) |

Safe questions got the expected answer in 921 of 990 cases (93%), directly or after confirmation.

The previous version had no confirmation step. It showed a value in 233 of the same 2,442 questions (9.5%).

[How the safety gate works](SAFETY.md)
