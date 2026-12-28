# Recording guide

A ninety-second walkthrough for the integrated local build. On the contract baseline, `make demo` prints a status message. Record the terminal only after that target actually answers questions.

| Time | Action | What should be visible |
|---|---|---|
| 0–15 s | Run `make demo`. Introduce the fictional PX-210 and its swing motor seal. | The synthetic-data warning, the question and the selected model. |
| 15–35 s | Ask “What torque does the manual list for the swing seal?” with serial 4200. Repeat with serial 5200. | In the seed fixture the values are 210 N·m and 245 N·m respectively. Check against the integrated documents before recording. |
| 35–55 s | Follow the path from E42 through the worn seal and its replacement to the specification. Open the cited section. | The applicable serial range, matching quote and safety notice. Leave both the model and serial visible. |
| 55–70 s | Ask for a specification absent from the synthetic manuals. | A refusal with a reason. Record the actual wording. |
| 70–90 s | Show the report produced by `make eval` and `make report`. | Compare the modes on the serial-break group and point to wrong-machine answers. If measurements are pending, show that state. |

## Capture checklist

Save a real terminal capture showing the question and graph path. Capture the local report at a 360 px viewport and on desktop. Record the source commit and fixture with each capture. Use the resulting terminal image in the README after integration. The [seed script](../tests/fixtures/mini.sql) supplies the rehearsal values. The [static report](site/index.html) can be opened directly from disk.
