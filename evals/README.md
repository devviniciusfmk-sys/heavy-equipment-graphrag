# Equipment evaluations

The answer keys come from the synthetic Pampa Ironworks manuals in block A at `9b02213`. Do not use these values on a real machine. The cases use contract v2. A technician has `public` and `dealer` access.

Run from the repository root with the project's Python environment. Use a private temporary directory for the uv cache when invoking uv. The key checker reads only the documents. It can check an extracted copy of block A before integration.

```sh
python scripts/check_cases.py --data data
python -m pytest evals
python -m evals.run --out /tmp/equipment-dev-fixture.json
python -m evals.report /tmp/equipment-dev-fixture.json
```

The default retriever always returns empty evidence. Its composer refuses. This negative control exercises all three mode paths on the dev split and labels the JSON and report as fixtures. Use a fresh output filename for each run.

## Integrated run

Supply one local factory that returns a contract-v2 `(Retriever, Composer)` pair. The integration owner provides the real retriever and the verified phase-one template composer. Mode changes only the request passed to the retriever. Keep text-only confidence and its restrictions on numeric and part claims active in all comparisons.

In the example below, `integration_adapter:build` stands for the integration owner's factory. After checking the 20 dev cases, freeze the backend and case keys. Use the same durable round directory across checkouts. Each test or combined run consumes one of three slots before reading the cases. A failed attempt still consumes its slot. List the round number, commit, date, outcome and result path in `docs/EVALS.md`.

```sh
python -m evals.run --factory integration_adapter:build --split dev --out dev.json
python -m evals.run --factory integration_adapter:build --split all --round 1 --out round-1.json --benchmark
python -m evals.report round-1.json > round-1.md
```

Keep the real JSON, generated table and round records together. The combined run covers the 40 cases in text, graph and hybrid modes. An emitted hybrid forbidden value makes the runner exit nonzero after writing the evidence. Pass `--baseline previous.json` to check each group's recall against an integrated report for the same cases and split. The first integrated run establishes the baseline.

## Reading the report

- Recall@5 is the fraction of each case's expected section IDs in the first five ranked hits, averaged across cases with expected sections. A refusal without expected sections has no recall denominator.
- A full path is a contiguous, directed sequence in one answer path. Required values must appear in the answer text. The forbidden-value check also reads quotes, warnings and confidence explanations visible to the technician. Source IDs and node names in metadata do not count as stated answers.
- Correct refusals need the exact reason. Undue refusals use answerable cases as their denominator. Each confidence level reports counts of correct and incorrect answers. A conflict needs citations to both sources.
- Optional latency covers 200 dev requests per mode, timed around retrieval and verified composition. The table gives nearest-rank p50 and p95 in milliseconds and records the host platform beside the run. Timing uses the dev set even for a combined quality run.
- The template evaluations measure search, rules and refusals. They do not measure an LLM.
