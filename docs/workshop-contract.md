# Workshop API v2.1

The public configuration exposes only /v1/real. The other two paths return HTTP 404 before identity, quota or body processing. The manual index is never loaded in that configuration. Only WORKSHOP_EXTRA_ROUTES=1 enables both optional paths at startup or in the local command. Leave it unset for the public demo.

Additional cards require a specific clue or a shared reviewed observation. Oil alone does not distinguish a rear breather from a hydraulic breather or identify a final drive. The demo page owns the separate ready-made questions. These endpoints never run them, even when the input matches a preset. Keep the original route on refusals and errors. Do not retry through a different collection.

## Send one question

Use POST with a UTF-8 application/json object and no query string. Never store the question in a URL, header, log, analytics event or cache. There is no password, file endpoint, import, export, model provider or agent on these routes.

| Path | Required | Optional | HTTP 200 |
|---|---|---|---|
| /v1/real | question, language | none | Reviewed M9, MSHA or 30 CFR material, or a refusal |
| /v1/fictional | question, lockout_confirmed | model, serial | Fixed safe explanation and a pointer to the ready-made questions |
| /v1/pages | question | none | Up to five M9 pages or no_page |

The body limit is 2048 bytes including whitespace. Only unique keys are accepted. The question is a string with 1 to 300 Unicode code points before trimming, at least one non-space character and no control characters. Fictional questions need at least three characters after trimming. Use language en or pt. A supplied model must be a nonblank string of at most 40 characters. A serial must be an integer from 1 to 2147483647. Do not send null for missing fields. Confirmation must be a JSON boolean on each request. Neither the question nor a previous request can set it.

Run the command from the checkout with the project Python. Give it one object via standard input.

```sh
python3 -I -B scripts/workshop_request.py <<'JSON'
{"route":"/v1/real","body":{"question":"M9 track adjuster cylinder condition","language":"en"}}
JSON
```

The wrapper has exactly route and body, at most 4096 bytes including surrounding whitespace. The body value counts from its first token through its last. The command prints the same single JSON body as a POST under equivalent conditions. Exit 0 means 200 including refusals, 2 means 4xx and 3 means 5xx. There is no raw mode. The CLI runs locally with its own visitor and counter. Invoke it serially. HTTP method, media and query parameters have no CLI equivalent. Malformed envelopes fail before dispatch.

## Read the result

Use status first. A 200 can be answered or refused. A rejected input or service error uses the table below. The real and fictional 200 bodies contain text, reason and path. Never display a diagnostic payload as an answer.

| Path field | Meaning |
|---|---|
| machine | Object with model and serial. Both fields are null on every early fictional refusal, even if the request supplied a valid model or serial. Only a fictional lookup that ran can report the canonical model and serial it used. A selected M9 card supplies its checked model. No M9 serial is read. |
| sections | Ordered objects with id and title. Only approved pairs are shown. |
| edges | Ordered source, relation, target and section objects from retrieval. Use source and target as display labels. Link section to sections.id for cards and fictional paths. An MSHA case uses the dated report as its section. Render CITES against the exact cited_rule of the case. |
| safety | Objects with rule and reason for decisions actually applied. Early stops use early_refusal. A v4 refusal uses v4_refusal. The final restriction on free questions uses free_question. A filtered retrieval uses safe_omission. Real restrictions use no_torque_value or source_selection. Every real card, including a torque reference, also has a repair_lockout entry. Display its localized reason in full, including the regulatory link. The corresponding source has a null page. |
| sources | Objects with page and link for the selected sources. Printed labels are strings. HTML sources use null. No fictitious page or link is generated. |

An unexecuted stage has an empty list. The path records publicly safe retrieval details, before the composer decides whether the evidence supports an answer. A no_evidence result can therefore contain an earlier retrieval link. Some retrieved sections and operational relations are intentionally omitted. SECTION connects the machine to a section. DESCRIBES, COMPONENT and CHECK describe findings, components and checks. ON_PAGE identifies the printed page. A finding is not a diagnosis. Never treat retrieval as an instruction.

**Real.** Expect origin real, language, status, reason, text, items and path. For answered, reason is null. For a card answer, text contains one to three sentences from the selected cards, with printed pages. Display up to three cards in the given order. General requests for the entire catalog have no safe match. Each title follows language. The graph uses reviewed observations to rank related cards. A thrown track can lead to another card through the shared observation. Each item has kind and an HTTPS link. A card includes section_id, title, text, printed page and physical pdf_page. Use the link fragment for the physical page. A standard has citation, text and scope_link. A case has date, cited_rule and text. The collection includes 24 cards on 13 pages, seven cases and one standard. The supported refusal reasons are ambiguous_source, out_of_scope, no_safe_reference and torque_without_value. A torque refusal with a single match supplies the card reference without its technical text. Without one clear match, ask for clarification and do not infer a page. For a hazardous intervention, keep the refusal visible. The safety entry marks unsafe_request. Show the separate general standard and one related case. Only the CITES edge identifies the rule attributed to that report. The general standard may differ.

**Fictional.** All free questions return refused after validation. PX-210, PL-150 and PD-90 are the recognized models. The fixed engine checks the model and serial and runs on the synthetic collection only. The service uses the refusal code and discards the generated answer, citations and facts. A successful internal answer becomes guided_only. Other reasons are missing_model, missing_serial, unknown_machine, no_evidence, out_of_scope, unsafe_request, needs_lockout_confirmation, conflicting_sources and failed_verification. Show the safe English text and direct the visitor to the page's ready-made questions. Confirmation never unlocks a value, procedure, tool or part. No source links appear here. This endpoint has no language field. Graph labels show English and Portuguese together. Only allowlisted paths connect symptoms to possible causes (INDICATES) and causes to system families (LOCATED_IN). A CHECK label names a retrieved check without operational details. Suppress any unknown path. Never show private identifiers.

**Pages.** Expect status and pages only on success. Each result contains number as a string, link to the original and optionally subject from the first approved card by section ID. A short printed label takes priority over the physical page number. Keep the returned relevance order. Pages must match all search terms. Co-occurring technical and diagnostic terms determine rank, with physical page as a tie-breaker. The pinned -20-1 search covers technical chapters 2 through 4 and excludes front and back matter, chapter openings and the troubleshooting index. No card is needed for a hit. A miss adds reason no_page and returns an empty list. No path, snippets, images, listing, page selection or pagination.

## Handle errors

All application errors include status rejected and reason. Only 400 includes field, limited to body, question, language, model, serial or lockout_confirmed. Do not retry a failed request automatically.

| HTTP | Reasons |
|---|---|
| 400 | invalid_request for malformed or duplicate JSON, invalid envelope, query string, detected extraction or navigation. unknown_field for extra keys. invalid_type for invalid type, control, missing required field, language or range. invalid_lockout_confirmed for absent or nonboolean confirmation. empty_question, question_too_short, question_too_long and body_too_large for bounds. |
| 404 | not_found for disabled routes |
| 405 | method_not_allowed |
| 415 | unsupported_media_type |
| 429 | daily_visitor_limit or daily_total_limit |
| 503 | busy, deadline_exceeded or source_unavailable |
| 500 | internal_error |

Two active requests share a single process with a 256 MiB address-space ceiling. The two-second HTTP application deadline includes quota persistence, body reading and dispatch. A busy process refuses without queueing. One admitted attempt counts once even on a later error. A visitor already at 40 cannot spend another visitor's balance. The daily aggregate is 400 across routes and takes priority when both are reached. Counters survive a restart and roll at midnight in America/Sao_Paulo. An unavailable counter fails closed. One visitor means an IPv4 address or IPv6 /64. Shared networks can share quota and changing networks can change identity. See Local API for startup, shutdown, trusted proxy requirements and recovery. Check the real proxy before opening the demo.
