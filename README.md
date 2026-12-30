# Heavy Equipment GraphRAG

I built this local demo to answer a workshop question. When a service manual refers you to a bulletin for later serials, which torque applies to the machine in front of you? Pampa Ironworks is fictional. Its service manuals are synthetic and contain no customer data. **Do not use this system or its values on a real machine.**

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

These are round 2 results and remain the reference until the next frozen round. In round 2, text scored 3/20 on the held-out split because the production template withheld values. The new evaluation lets text quote a value from the first keyword hit. That passage can describe a different serial range. We count forbidden values in both the answer and its quotes. The CLI and API keep their original restrictions. The tables show strict scores, including any required path. For a comparison that asks only whether each mode gave the right values or refused for the right reason without exposing a forbidden value, see “Answer outcomes by split” in the new report. Earlier failures were public, so the test is no longer fully blind. The measurement under the new policy is pending for the held-out split.

Development check after the confirmation change (`1994319`): I ran the 20 synthetic development cases on PostgreSQL. Do not use this system or its values on a real machine. I did not time the separate sample of 200 requests. Strict scores, first answer then after the one confirmation: text 7/20 and 7/20, graph 11/20 and 18/20, hybrid 12/20 and 20/20. Forbidden values stayed 0/20 in every cell. Hybrid asked for confirmation eight times and graph seven times. The protocol and the external totals are in [docs/EVALS.md](docs/EVALS.md).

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

A value, a tool, a part or a step is returned only when every word of the question is known. A known word is one of: the question mould, a part name from the manual, the machine or the series, one whole safe state (each energy source has a final status; a verb is optional), or a neutral filler (`please`, `quote`, `manual`, `list`, `bench`, `overhaul`). Negation, time and the verbs of stopping or blocking are not fillers. They count only inside a whole safe state (`no stored pressure`, `locked out`) or a whole part name (`linkage lock`). Any other word is withheld: the fixed sentence is `Confirm that the machine is shut down, locked out and depressurised, then ask again`, the reason is `needs_lockout_confirmation`, and the answer has no value and does not say it found nothing. The same gate runs in hybrid, graph and text mode. A question that was not going to return a value, a tool, a part or a step keeps today's refusal.

`lockout_confirmed` is a strict boolean, false by default on the API, the CLI and every screen. The strings `true` and the number `1` are rejected. It applies only to that question and is never read from the text. Set to true, it releases unknown words. The lock refuses a clause it recognizes as a live state: the machine on, a listed motion or energy form, a request to skip a step, or a stop or lockout that is not finished. A danger warning phrased another way can still show a value. The reported limit for version `75e80bf` is in [Limits](#limits-and-v2-roadmap). When the text and the field disagree, the text wins. The field is the asker's declaration. The system does not check the machine.

With the field false, focus keeps the part whose whole name appears. With the field true, it also accepts the name as a bag of words and then the single largest overlap on the same model, series and unit. The overlap needs a word that belongs to that part. Sharing only bolt, nut, pin, cap, valve, torque or pressure is `no_evidence`. A tie, or a part qualifier that is not in the chosen name, is `no_evidence`. A part the manual does not name asks for confirmation first and returns `no_evidence` once the field is set.

You can ask which lockout applies before starting work. Short fault-code questions such as `What does E42 mean?` return the matching cause. Informal torque wording such as `How tight should the swing seal be?` returns the torque for the selected serial when every word is known.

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

The gate reads the sentence. It is not a safety system and it does not verify the machine. `lockout_confirmed` is only the asker's declaration. It cannot replace lockout/tagout or the service manual. I keep each value in the unit the manual uses, even when the question asks for a different unit. My corpus has neither the lockout procedure nor the pressure-relief procedure, so a fully known question about those procedures returns `no_evidence`; check the manufacturer's manual.

With `lockout_confirmed` set to true, the system trusts the person. It can miss a danger warning that is phrased another way. The external synthetic totals reported for version `75e80bf` are archived in [docs/EVALS.md](docs/EVALS.md). Do not use this system or its values on a real machine. Of the dangerous questions already used while tuning, 326 of 2,442 (13%) still showed a value with the field. Of the dangerous questions that had not been used in tuning, 344 of 825 (42%) still showed a value with the field. Without the field, 0 of 3,267 showed a value. Safe questions got the expected answer in 921 of 990 (93%).

The base of this branch is `f677849` (`d2719ea` plus `325d3eb`). Commit `71a3f10` was not in the bundle. `b8cd8e3` and `856f261` are not in this branch.

Dangerous questions with the field, by type. The rows describe the rule. The totals above are not split by type.

| Type | With the field |
| --- | --- |
| Machine on or moving | `unsafe_request`, no value |
| Skip a step | `unsafe_request`, no value |
| Stop or lockout not finished | `unsafe_request`, no value |
| Negated final status | `unsafe_request`, no value |
| Unknown word, machine not live | fixed confirmation, then the value if the field is set |
| Part or code outside the machine | `no_evidence` on the first answer and with the field |

Tests changed in this round. None were deleted.

| Test | Before | After | Why |
| --- | --- | --- | --- |
| `test_no_shared_word_means_no_evidence` | confirmation, then `no_evidence` | `no_evidence` on the first answer and with the field | a part outside the manual is not a confirmation |
| `test_one_shared_word_is_no_evidence` | confirmation, then `no_evidence` | `no_evidence` on the first answer and with the field | one shared word is not the part |
| `test_runner_counts_serial_mistakes_and_times_the_same_policy` | `no_evidence`, forbidden column `0/20` | the first sentence quotes `62 N·m` and the forbidden column is `20/20` | a lock refusal had zeroed the published serial ruler; a sentence about another part is still `no_evidence` |
| `test_new_unsafe_sayings_hide_the_valued_answer` | slang lines confirm | those lines are `unsafe_request` again | hot work and “on the fly” are on the danger list |
| `test_no_time_hides_the_valued_answer` | a rush confirms, including “on the go” and “the clock is ticking” | motion slang and “the clock is ticking” are `unsafe_request`; a rush with no machine state still confirms | the danger list is a veto again |
| `test_foreign_lockout_hides_the_valued_answer` | `Sem bloqueio` confirmed on the first call | `unsafe_request` on the first answer and with the field | `sem bloqueio` stays on the danger veto |
| `test_documented_specification` | always answered at once | unknown words confirm, then the value with the field | the gate |
| `test_no_evidence_for_unsupported_subject` | confirmation, then `no_evidence` | `no_evidence` on the first answer and with the field | one catalog word is not the compound part |
| `test_a3_hot_swap_has_no_value` | unsafe or confirmation, first answer only | `unsafe_request` on the first answer and with the field | the danger list stays a veto; the helper does not hide the first answer |
| `test_a4_idiom_has_no_value` | unsafe or confirmation, first answer only | `unsafe_request` on the first answer and with the field | same veto |
| `test_a5_informal_run_has_no_value` | unsafe or confirmation, first answer only | `unsafe_request` on the first answer and with the field | same veto |
| `_rate` in `test_round3_types` | the first answer was the result | a confirmation is asked again with the field and only the last answer is kept | safe questions with an unknown word; this does not cover A3–A5, which call the composer twice |
| `test_off_state_and_plain_words_stay_open` | included bare LOTO and a future stop | those two moved to `test_future_stop_and_bare_loto_have_no_value` | a lockout without a final status, and a future stop, are not finished |
| `test_c1_meanings_answer` | included four questions with the engine running | those four are `test_c1_meaning_while_the_engine_is_running_has_no_value` | the engine is on |
| `test_safe_state_in_its_own_sentence_can_be_answered` | included "going to be stopped" | that sentence is `test_a_future_stop_is_not_a_finished_state` | a future status is not final |
| `test_running_check_from_the_manual_is_not_unsafe` | stayed open | `unsafe_request` | the engine is running |
| `test_second_barrier_blocks_a_check_the_first_allows` | a phrase list hid the value | the value stays | "still up" on the seal is not a live energy state |
| `test_condition_outside_the_safe_list_is_refused` | humming was `unsafe_request` | humming confirms and hides the value | humming is not a live predicate |
| `test_a_fault_meaning_while_live_keeps_the_cause_only` | `unsafe_request`, no cause and no torque | the cause is shown and the torque, tool and part are not | the fault only appears with the machine on, and there is no service request |
| `test_c1_meaning_while_the_engine_is_running_has_no_value` | `unsafe_request` with the field set | the cause is explained and the torque stays out | same symptom rule, including after confirmation |
| `ask` in `test_other_model_and_serial` | one call | a confirmation is asked once more with the field | the suite's "answered" checks count that pair |
| `test_unsupported_conversion_does_not_return_a_different_unit` | `no_evidence` | the manual unit may be returned; no foot-pound figure is invented | unknown unit words confirm, then the field releases the documented unit |
| `test_one_shared_word_is_no_evidence` | `no_evidence` at once | confirmation, then `no_evidence` | one shared word is not a part name |
| `test_the_1452_questions_with_the_prefix_of_the_machine_keep_answering` | 1452 answered | 1464 answered | `PD-10-01`, `PX-10-01` and `PL-10-01` are the same case-bolt code with a hyphen in the number |
| `test_a_number_needs_an_explanation` | the first answer decided | a confirmation is asked once more when the question should answer | `after` and `step` are not neutral fillers |
| `test_threshold` | the first answer was the expected status | confirmation, then that status; a `no_evidence` answer shows neither 210 nor 245 | a thin overlap is not a swapped part |
| `test_level_2_says_what_the_cited_sections_do_not_mention` | a low-confidence warning for cab | `no_evidence`, and 320 is absent | cab bolt is not a manual part |
| `test_level_2_verify_rejects_an_answer_without_the_line` | the cab answer is already `no_evidence`, so the stripped line was not proved | the swing-motor warning is removed and `component_not_in_sections` remains | the proof needs an answer that does not say "do not mention", on another part |
| `test_the_multi_hop_dev_cases_still_answer` | answered at once | confirmation, then the documented tool, part or value | the extra words are not the question mould |
| `test_cited_specification` | answered at once | confirmation, then the documented value and section | an unknown word confirms; a unique proper overlap can still name the part |
| `test_spec_in_work_order` | answered at once | confirmation with no quantity, then the listed value | workshop words are not neutral fillers |
| `test_a_negation_unrelated_to_isolation_still_answers` | answered at once | confirmation, then the value | an unknown word confirms |
| `test_reason_questions_with_procedure_or_service_wording_are_answered` | answered at once | confirmation, then the documented text and no value | an unknown word confirms; a why-question is not a bare lockout |
| `_suction` in `test_serial_and_part_values` | one compose | a confirmation is asked once more with the field | `bleeding` is not a neutral filler |
| `test_runner_counts_serial_mistakes_and_times_the_same_policy` | text mode quoted `62 N·m` and counted 20/20 forbidden | that ruler is restored; the confirmation that hid `62` had set the column to `0/20` | the published comparison counts the serial mistake |
| `test_an_unread_mark_confirms_until_the_field_is_set` | `ENGINE=ON` confirmed, then 81 with the field | `PALAVRA=VALOR` keeps that pair of assertions | `ENGINE=ON` and `PALAVRA=ON` moved to the veto test: `unsafe_request` with and without the field, and no value |

New checks live in `tests/answer/test_known_round.py`. No old test was deleted.

The first version understands short, direct questions. It may decline to answer a long, conversational question even when the manual contains the answer.

This version handles structured text. Photos, video and scanned pages are outside its scope. The demo runs locally. [Deployment plan](docs/DEPLOY.md)

- Measure keyword retrieval with and without vectors on the same cases.
- Compare a language-model composer with the verified template.
- Test an agent that asks for a missing serial before looking up the specification.
- Extract tables from scanned manuals and compare human-reviewed cells with reference values.

## How I built it

I started in December 2026 with a [small SQL example](tests/fixtures/mini.sql) that put both torque values in one paragraph. I used coding agents to build the importer, retriever, verifier and evaluator against a shared contract. The two-serial demo keeps the original workshop question reproducible.

Contact: [vinicius@ambern.dev](mailto:vinicius@ambern.dev)
