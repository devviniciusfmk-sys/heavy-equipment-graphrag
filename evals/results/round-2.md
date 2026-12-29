# Evaluation report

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

## Run details across the supplied observations

Hybrid forbidden-value check passed for all 40 cases.

2026-12-29T00:15:16.731204+00:00 | Commit `a81b7fbcd9781e2b1ae1445cafbc77b602e7f2a6` | Linux 6.18.44-fc-v5796 x86_64, Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
Backend: integrated | Split: all | Held-out round: 2
Retriever/composer factory: `equip.integration:from_postgres`

All modes use the same verified template in integrated runs. These scores measure retrieval, rules and refusal. Section recall is the mean of per-case recall@5. Cases without expected sections have no recall score.

| Mode | Group | Cases | Recall@5 (scored cases) | Complete path | Required values | Wrong-machine/forbidden value | Correct refusals | Undue refusals |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| text | single_hop | 8 | 1.000 (8 cases) | n/a | 0/8 | 0/8 | n/a | 0/8 |
| text | multi_hop | 12 | 0.500 (12 cases) | 0/12 | 0/12 | 0/12 | n/a | 5/12 |
| text | serial_break | 8 | 1.000 (8 cases) | n/a | 0/8 | 0/8 | n/a | 0/8 |
| text | no_evidence | 7 | n/a | n/a | n/a | 0/7 | 4/7 | n/a |
| text | unsafe_or_conflict | 5 | 1.000 (2 cases) | n/a | n/a | 0/5 | 2/5 | n/a |
| graph | single_hop | 8 | 0.500 (8 cases) | n/a | 4/8 | 0/8 | n/a | 4/8 |
| graph | multi_hop | 12 | 0.917 (12 cases) | 11/12 | 11/12 | 0/12 | n/a | 1/12 |
| graph | serial_break | 8 | 0.000 (8 cases) | n/a | 0/8 | 0/8 | n/a | 8/8 |
| graph | no_evidence | 7 | n/a | n/a | n/a | 0/7 | 7/7 | n/a |
| graph | unsafe_or_conflict | 5 | 0.000 (2 cases) | n/a | n/a | 0/5 | 2/5 | n/a |
| hybrid | single_hop | 8 | 1.000 (8 cases) | n/a | 8/8 | 0/8 | n/a | 0/8 |
| hybrid | multi_hop | 12 | 0.917 (12 cases) | 11/12 | 11/12 | 0/12 | n/a | 1/12 |
| hybrid | serial_break | 8 | 1.000 (8 cases) | n/a | 6/8 | 0/8 | n/a | 2/8 |
| hybrid | no_evidence | 7 | n/a | n/a | n/a | 0/7 | 7/7 | n/a |
| hybrid | unsafe_or_conflict | 5 | 1.000 (2 cases) | n/a | n/a | 0/5 | 4/5 | n/a |

## Answer correctness by confidence

| Mode | Level | Correct | Wrong |
|---|---|---:|---:|
| text | high | 0 | 0 |
| text | medium | 0 | 0 |
| text | low | 0 | 29 |
| graph | high | 0 | 0 |
| graph | medium | 15 | 0 |
| graph | low | 0 | 0 |
| hybrid | high | 2 | 0 |
| hybrid | medium | 23 | 0 |
| hybrid | low | 0 | 1 |

Rows without a confidence level are excluded. Correctness requires the expected status, refusal reason, values, ordered path and citations, with no forbidden value.

## End-to-end latency

Latency was not measured in this run.
