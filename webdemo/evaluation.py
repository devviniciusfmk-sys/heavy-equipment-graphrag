"""Build the evaluation page data from the official result file. No number is typed by hand."""

import json
from pathlib import Path
from typing import Any

from evals.graders import Grade
from evals.report import macro_recall, ratio, stage_grade, validate_matrix
from evals.results import MODES, Run

from webdemo.server import ROOT

SOURCE = "evals/results/round-3.json"
OUTPUT = ROOT / "web" / "data" / "evaluation.json"


def _row(rows: list[Grade]) -> dict[str, str]:
    recall = macro_recall(rows)
    return {
        "correct": ratio([r.correct for r in rows]),
        "recall": "n/a" if recall is None else f"{float(recall):.3f}",
        "wrong_value": ratio([bool(r.forbidden) for r in rows]),
        "correct_refusals": ratio([r.refused and r.refusal_ok for r in rows if r.should_refuse]),
        "undue_refusals": ratio([r.refused for r in rows if not r.should_refuse]),
    }


def _problem(row: Grade) -> str:
    if row.forbidden:
        return "wrong_value"
    if row.refused and not row.should_refuse:
        return "undue_refusal"
    if row.should_refuse and not row.refused:
        return "missed_refusal"
    return "other"


def build(source: Path = ROOT / SOURCE) -> dict[str, Any]:
    run = Run.model_validate_json(source.read_text("utf-8"))
    validate_matrix(run)
    grades = {
        stage: [stage_grade(obs, stage) for obs in run.observations]
        for stage in ("first", "confirmed")
    }
    splits = {
        split: {
            mode: {
                stage: _row([g for g in rows if g.split == split and g.mode == mode])
                for stage, rows in grades.items()
            }
            for mode in MODES
        }
        for split in ("test", "dev")
    }
    hybrid = [obs for obs in run.observations if obs.grade.mode == "hybrid"]
    # Case ids and grades only. Question and answer text never leave the result file.
    errors = [
        {"id": g.id, "split": g.split, "problem": _problem(g)}
        for g in grades["confirmed"]
        if g.mode == "hybrid" and not g.correct
    ]
    return {
        "source": SOURCE,
        "commit": run.commit,
        "measured_at": run.timestamp[:10],
        "backend": "PostgreSQL",
        "splits": splits,
        "test_count": sum(obs.grade.split == "test" for obs in hybrid),
        "hybrid_confirmations": sum(obs.retried for obs in hybrid),
        "errors": errors,
    }


def main() -> None:
    OUTPUT.write_text(json.dumps(build(), indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
