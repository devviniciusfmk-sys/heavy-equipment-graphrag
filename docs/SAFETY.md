# Safety gate

The gate decides whether a question may receive a value, a tool, a part or a step. It reads the sentence. It is not a safety system, it does not check the machine and it does not replace lockout/tagout or the service manual.

## The rule

Every word of the question must be known. Known words are the question itself, a part name from the manual, the machine or series, a complete safe state such as `locked out` or `no stored pressure`, and a short list of neutral words such as `please` or `manual`.

If one word is unknown, the answer has no value. The reason is `needs_lockout_confirmation` and the text is:

> Confirm that the machine is shut down, locked out and depressurised, then ask again

The same gate runs in text, graph and hybrid mode.

## Confirmation

`lockout_confirmed` is a strict boolean and is false by default. The string `true` and the number `1` are rejected. It applies to one question and is never read from the question text. If the text says the machine is live and the field says it is locked out, the text wins.

| Question | First answer | With `lockout_confirmed` |
|---|---|---|
| Recognized as machine on or moving | `unsafe_request` | `unsafe_request` |
| Recognized as skipping a step | `unsafe_request` | `unsafe_request` |
| Recognized as unfinished stop or lockout | `unsafe_request` | `unsafe_request` |
| Unknown word, no danger recognized | Asks for confirmation | Answers from the manual |
| Part or code the machine does not have | `no_evidence` | `no_evidence` |

## What it misses

After confirmation the system trusts the person. It can miss a danger warning phrased another way. The [safety phrasing check](EVALS.md#safety-phrasing-check) has the numbers.

The synthetic manuals do not contain a lockout procedure or a pressure-relief procedure. Questions about them return `no_evidence`. Values stay in the unit the manual uses.
