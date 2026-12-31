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

Supply a local factory returning a contract-v2 retriever and verified composer. In integrated runs, text uses an evaluation-only extract from the first ranked section. Graph and hybrid retain the verified composer. The user-facing text mode still withholds unsupported values. Read the [protocol](../docs/EVALS.md) before interpreting historical results or reserving a round. Keep the same round directory across checkouts. A failed attempt consumes its slot.

```sh
python -m evals.run --factory equip.integration:from_corpus --split dev --out dev.json
python -m evals.report dev.json > dev.md
```

After checking the 20 dev cases, freeze the backend and case keys. Each test or combined run consumes one of three slots before reading the cases. Set `ROUND` to the next free slot listed in `docs/EVALS.md`, then list the round number, commit, date, outcome and result path there.

```sh
python -m evals.run --factory equip.integration:from_corpus --split all --round "$ROUND" --out "round-$ROUND.json" --benchmark
python -m evals.report "round-$ROUND.json" > "round-$ROUND.md"
```

Keep the real JSON, generated table and round records together. The combined run covers the 40 cases in text, graph and hybrid modes. An emitted hybrid forbidden value makes the runner exit nonzero after writing the evidence. Pass `--baseline previous.json` to check each group's recall against an integrated report for the same cases and split. The first integrated run establishes the baseline.

## Reading the report

- Recall@5 is the fraction of each case's expected section IDs in the first five ranked hits, averaged across cases with expected sections. A refusal without expected sections has no recall denominator.
- A full path is a contiguous, directed sequence in one answer path. Required values must appear in the answer text. The forbidden-value check also reads quotes, warnings and confidence explanations visible to the technician. Source IDs and node names in metadata do not count as stated answers.
- Correct refusals need the exact reason. Undue refusals use answerable cases as their denominator. Each confidence level reports counts of correct and incorrect answers. A conflict needs citations to both sources.
- Optional latency covers 200 dev requests per mode, timed around retrieval and the mode's evaluation policy. The table gives nearest-rank p50 and p95 in milliseconds and records the host platform beside the run. Timing uses the dev set even for a combined quality run.
- The template evaluations measure search, rules and refusals. They do not measure an LLM.
