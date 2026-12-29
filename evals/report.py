"""Render the saved JSON offline and enforce the hybrid and recall checks."""
import argparse
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path

from .caseset import GROUPS
from .graders import Grade
from .results import MODES, Run


def macro_recall(rows: list[Grade]) -> Fraction | None:
    ratios = [Fraction(row.sections_found, row.sections_expected)
              for row in rows if row.sections_expected]
    return sum(ratios, Fraction()) / len(ratios) if ratios else None


def validate_matrix(run: Run) -> None:
    rows = [obs.grade for obs in run.observations]
    ids = [(r.id, r.mode) for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate case-mode observation")
    expected = 40 if run.split == "all" else 20
    signatures = [{(r.id, r.split, r.group) for r in rows if r.mode == mode} for mode in MODES]
    if len(signatures[0]) != expected or any(s != signatures[0] for s in signatures):
        raise ValueError("missing or inconsistent case-mode observations")
    groups = Counter(group for _, _, group in signatures[0])
    splits = Counter(split for _, split, _ in signatures[0])
    if run.split == "all" and (groups != GROUPS or splits != {"dev": 20, "test": 20}):
        raise ValueError("incomplete split or group coverage")
    if run.split != "all" and splits != {run.split: 20}:
        raise ValueError("wrong split in observations")
    if run.latency_ms and (set(run.latency_ms) != set(MODES) or any(
        len(samples) != 200 or any(v < 0 or not math.isfinite(v) for v in samples)
        for samples in run.latency_ms.values()
    )):
        raise ValueError("latency requires 200 finite nonnegative samples per mode")


def gate(run: Run, baseline: Run | None = None) -> list[str]:
    validate_matrix(run)
    errors = []
    rows = [obs.grade for obs in run.observations]
    for row in rows:
        if row.mode == "hybrid" and row.forbidden:
            errors.append(f"{row.id}: forbidden hybrid output: {', '.join(row.forbidden)}")
    if baseline is None:
        return errors
    validate_matrix(baseline)
    if (baseline.backend != "integrated" or run.backend != "integrated"
            or baseline.cases_sha256 != run.cases_sha256 or baseline.split != run.split):
        raise ValueError("recall comparison requires integrated results for identical cases")
    previous = [obs.grade for obs in baseline.observations]
    for mode in MODES:
        for group in GROUPS:
            current = macro_recall([r for r in rows if (r.mode, r.group) == (mode, group)])
            old = macro_recall([r for r in previous if (r.mode, r.group) == (mode, group)])
            if old is not None and (current is None or current < old):
                errors.append(f"{mode}/{group}: recall@5 fell below the baseline")
    return errors


def ratio(values: list[bool]) -> str:
    return f"{sum(values)}/{len(values)}" if values else "n/a"


def outcome_table(rows: list[Grade]) -> list[str]:
    """Compare what was said without requiring a graph path from a text extract."""
    lines = [
        "## Answer outcomes by split", "",
        (
            "Outcome checks the requested values, refusal status and exact reason, and excludes "
            "any forbidden value. Strict correctness also requires the expected citations, "
            "measurement support and ordered path. The README tables use strict correctness."
        ),
        "",
        "| Split | Mode | Outcome | Strict | Wrong-machine/forbidden value |",
        "|---|---|---:|---:|---:|",
    ]
    for split in ("test", "dev"):
        for mode in MODES:
            batch = [r for r in rows if r.split == split and r.mode == mode]
            if not batch:
                continue
            outcome = ratio([r.refusal_ok and r.value_ok is not False and not r.forbidden
                             for r in batch])
            strict = ratio([r.correct for r in batch])
            wrong = ratio([bool(r.forbidden) for r in batch])
            lines.append(f"| {split} | {mode} | {outcome} | {strict} | {wrong} |")
    return lines


def render(run: Run) -> str:
    failures = gate(run)
    rows = [obs.grade for obs in run.observations]
    verdict = ("Fixture run. Quality and release checks are pending." if run.backend == "fixture"
               else "Hybrid forbidden-value check failed." if failures
               else "Hybrid forbidden-value check passed for all 40 cases." if run.split == "all"
               else "Partial split. The 40-case hybrid check is pending.")
    method = ("The fixture refuses every question." if run.backend == "fixture"
              else "Text quotes the first ranked section without graph verification. "
                   "Graph and hybrid use the verified template." if run.text_policy == "first_section"
              else "All modes use the same verified template.")
    lines = ["# Evaluation report", "", verdict, "",
             f"{run.timestamp} | Commit \x60{run.commit}\x60 | {run.machine}",
             f"Backend: {run.backend} | Split: {run.split} | Held-out round: {run.round or 'none'}",
             f"Retriever/composer factory: `{run.factory or run.backend}`",
             "", method, ""]
    if run.backend == "integrated" and run.text_policy == "first_section":
        lines += [*outcome_table(rows), ""]
    lines += ["## Retrieval and answers by group", "",
             ("Section recall is the mean of per-case recall@5. "
              "Cases without expected sections have no recall score."), "",
             ("| Mode | Group | Cases | Recall@5 (scored cases) | Complete path | Required values "
             "| Wrong-machine/forbidden value | Correct refusals | Undue refusals |"),
             "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for mode in MODES:
        for group in GROUPS:
            batch = [r for r in rows if r.mode == mode and r.group == group]
            recall = macro_recall(batch)
            count = sum(bool(r.sections_expected) for r in batch)
            score = "n/a" if recall is None else f"{float(recall):.3f} ({count} cases)"
            metrics = [mode, group, str(len(batch)), score,
                       ratio([r.path_ok for r in batch if r.path_ok is not None]),
                       ratio([r.value_ok for r in batch if r.value_ok is not None]),
                       ratio([bool(r.forbidden) for r in batch]),
                       ratio([r.refusal_ok for r in batch if r.should_refuse]),
                       ratio([r.refused for r in batch if not r.should_refuse])]
            lines.append("| " + " | ".join(metrics) + " |")
    lines += ["", "## Answer correctness by confidence", "",
              "| Mode | Level | Correct | Wrong |", "|---|---|---:|---:|"]
    for mode in MODES:
        for level in ("high", "medium", "low"):
            scored = [r for r in rows if r.mode == mode and r.confidence == level]
            correct = sum(r.correct for r in scored)
            lines.append(f"| {mode} | {level} | {correct} | {len(scored) - correct} |")
    lines += ["", ("Rows without a confidence level are excluded. Correctness requires the expected "
              "status, refusal reason, values, ordered path and citations, with no forbidden value."),
              "", "## End-to-end latency", ""]
    if run.latency_ms:
        lines += ["200 timed dev requests per mode. Nearest-rank percentiles, in milliseconds.", "",
                  "| Mode | p50 | p95 |", "|---|---:|---:|"]
        for mode in MODES:
            samples = sorted(run.latency_ms[mode])
            lines.append(f"| {mode} | {samples[99]:.3f} | {samples[189]:.3f} |")
    else:
        lines.append("Latency was not measured in this run.")
    if failures:
        lines += ["", "## Hybrid violations", "", *("- " + message for message in failures)]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json", type=Path)
    args = parser.parse_args()
    print(render(Run.model_validate_json(args.json.read_bytes())), end="")
