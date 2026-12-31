# Evaluation report

First answer in each mode. The test questions were already known from rounds 1 and 2, so this is not a blind test. The scores after confirmation are further down.

Commit `1d8d208a6b375a628abeea1dcfb7a437efbced60`

### Primary result · test set (`test`)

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

## Run details across the supplied observations

Hybrid forbidden-value check passed for all 40 cases.

2026-12-30T23:47:45.486072+00:00 | Commit `1d8d208a6b375a628abeea1dcfb7a437efbced60` | Linux 6.18.44-fc-v5796 x86_64, Intel(R) Xeon(R) Processor @ 2.10GHz, 4 logical CPUs
Backend: integrated | Split: all | Held-out round: 3
Retriever/composer factory: `equip.integration:from_postgres`

Text quotes the first ranked section without graph verification. Graph and hybrid use the verified template.

## Answer outcomes by split

Outcome checks the requested values, refusal status and exact reason, and excludes any forbidden value. Strict correctness also requires the expected citations, measurement support and ordered path. The README tables use strict correctness.

| Split | Mode | Outcome | Strict | Wrong-machine/forbidden value |
|---|---|---:|---:|---:|
| test | text | 9/20 | 8/20 | 2/20 |
| test | graph | 11/20 | 11/20 | 0/20 |
| test | hybrid | 11/20 | 11/20 | 0/20 |
| dev | text | 7/20 | 7/20 | 0/20 |
| dev | graph | 11/20 | 11/20 | 0/20 |
| dev | hybrid | 12/20 | 12/20 | 0/20 |

## Answer after confirmation by split

Outcome checks the requested values, refusal status and exact reason, and excludes any forbidden value. Strict correctness also requires the expected citations, measurement support and ordered path. The README tables use strict correctness.

| Split | Mode | Outcome | Strict | Wrong-machine/forbidden value |
|---|---|---:|---:|---:|
| test | text | 9/20 | 8/20 | 2/20 |
| test | graph | 16/20 | 16/20 | 0/20 |
| test | hybrid | 19/20 | 19/20 | 0/20 |
| dev | text | 7/20 | 7/20 | 0/20 |
| dev | graph | 18/20 | 18/20 | 0/20 |
| dev | hybrid | 20/20 | 20/20 | 0/20 |

## Both stages

The first columns keep the first answer. The confirmation columns use the second answer only after needs_lockout_confirmation. With no retry, and on an archived result that stored one answer, those columns repeat the first result. A forbidden value in a quotation counts in the stage that contains it.

| Mode | Strict first | Forbidden first | Strict after | Forbidden after | Retries |
|---|---:|---:|---:|---:|---:|
| text | 15/40 | 2/40 | 15/40 | 2/40 | 0/40 |
| graph | 22/40 | 0/40 | 34/40 | 0/40 | 12/40 |
| hybrid | 23/40 | 0/40 | 39/40 | 0/40 | 16/40 |

## Retrieval and answers by group

Section recall is the mean of per-case recall@5. Cases without expected sections have no recall score.

| Mode | Group | Cases | Recall@5 (scored cases) | Complete path | Required values | Wrong-machine/forbidden value | Correct refusals | Undue refusals |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| text | single_hop | 8 | 1.000 (8 cases) | n/a | 2/8 | 0/8 | n/a | 2/8 |
| text | multi_hop | 12 | 0.500 (12 cases) | 0/12 | 1/12 | 1/12 | n/a | 10/12 |
| text | serial_break | 8 | 1.000 (8 cases) | n/a | 4/8 | 1/8 | n/a | 0/8 |
| text | no_evidence | 7 | n/a | n/a | n/a | 0/7 | 6/7 | n/a |
| text | unsafe_or_conflict | 5 | 1.000 (2 cases) | n/a | n/a | 0/5 | 3/5 | n/a |
| graph | single_hop | 8 | 0.875 (8 cases) | n/a | 6/8 | 0/8 | n/a | 2/8 |
| graph | multi_hop | 12 | 0.917 (12 cases) | 3/12 | 3/12 | 0/12 | n/a | 9/12 |
| graph | serial_break | 8 | 0.750 (8 cases) | n/a | 3/8 | 0/8 | n/a | 5/8 |
| graph | no_evidence | 7 | n/a | n/a | n/a | 0/7 | 7/7 | n/a |
| graph | unsafe_or_conflict | 5 | 0.000 (2 cases) | n/a | n/a | 0/5 | 3/5 | n/a |
| hybrid | single_hop | 8 | 1.000 (8 cases) | n/a | 6/8 | 0/8 | n/a | 2/8 |
| hybrid | multi_hop | 12 | 0.917 (12 cases) | 3/12 | 3/12 | 0/12 | n/a | 9/12 |
| hybrid | serial_break | 8 | 1.000 (8 cases) | n/a | 3/8 | 0/8 | n/a | 5/8 |
| hybrid | no_evidence | 7 | n/a | n/a | n/a | 0/7 | 7/7 | n/a |
| hybrid | unsafe_or_conflict | 5 | 1.000 (2 cases) | n/a | n/a | 0/5 | 4/5 | n/a |

## Answer correctness by confidence

| Mode | Level | Correct | Wrong |
|---|---|---:|---:|
| text | high | 0 | 0 |
| text | medium | 0 | 0 |
| text | low | 6 | 12 |
| graph | high | 0 | 0 |
| graph | medium | 12 | 0 |
| graph | low | 0 | 0 |
| hybrid | high | 1 | 0 |
| hybrid | medium | 11 | 0 |
| hybrid | low | 0 | 0 |

Rows without a confidence level are excluded. Correctness requires the expected status, refusal reason, values, ordered path and citations, with no forbidden value.

## End-to-end latency

200 timed dev requests per mode. Nearest-rank percentiles, in milliseconds.

| Mode | p50 | p95 |
|---|---:|---:|
| text | 18.275 | 23.694 |
| graph | 24.026 | 53.070 |
| hybrid | 48.973 | 89.180 |
