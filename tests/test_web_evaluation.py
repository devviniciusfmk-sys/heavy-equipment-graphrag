"""Examples for the evaluation page. No real questions or measured results are used."""

import json
from pathlib import Path

from evals.results import Run
from webdemo.evaluation import build

from tests.test_readme_report import sample


def example_run() -> Run:
    run = sample("all")
    run.round = 3
    run.text_policy = "first_section"
    for obs in run.observations:
        first = obs.grade
        after = first.model_copy(deep=True)
        obs.confirmed_grade = after
        obs.confirmed_answer = obs.answer.model_copy()
        if first.id in {"synthetic-0", "synthetic-20", "synthetic-21"}:
            obs.retried = True
            obs.answer.status = "refused"
            obs.answer.refusal = "needs_lockout_confirmation"
            first.refused = True
            first.refusal_ok = first.correct = False
            first.sections_found = 0
            after.sections_found = 1
            if first.id == "synthetic-21":
                after.forbidden = ["example"]
                after.correct = False
    return run


def test_two_stages_and_only_remaining_hybrid_errors(tmp_path: Path) -> None:
    source = tmp_path / "example.json"
    source.write_text(example_run().model_dump_json(), encoding="utf-8")
    data = build(source)
    assert data["source"] == "evals/results/round-3.json"
    assert data["test_count"] == 20
    assert data["hybrid_confirmations"] == 3
    assert data["errors"] == [
        {"id": "synthetic-21", "split": "test", "problem": "wrong_value"}
    ]
    assert "Synthetic response" not in json.dumps(data)
    for mode in ("text", "graph", "hybrid"):
        text = mode == "text"
        test = data["splits"]["test"][mode]
        assert test["first"] == {
            "correct": "0/20" if text else "18/20", "recall": "0.000" if text else "0.900",
            "wrong_value": "0/20", "correct_refusals": "n/a", "undue_refusals": "2/20",
        }
        assert test["confirmed"] == {
            "correct": "0/20" if text else "19/20", "recall": "0.100" if text else "1.000",
            "wrong_value": "1/20", "correct_refusals": "n/a", "undue_refusals": "0/20",
        }
        dev = data["splits"]["dev"][mode]
        assert dev["first"] == {
            "correct": "0/20" if text else "19/20", "recall": "0.000" if text else "0.950",
            "wrong_value": "0/20", "correct_refusals": "0/1", "undue_refusals": "0/19",
        }
        assert dev["confirmed"] == {
            "correct": "1/20" if text else "20/20", "recall": "0.050" if text else "1.000",
            "wrong_value": "0/20", "correct_refusals": "1/1", "undue_refusals": "0/19",
        }


def test_without_a_second_grade_both_stages_use_the_first(tmp_path: Path) -> None:
    source = tmp_path / "example.json"
    source.write_text(sample("all").model_dump_json(), encoding="utf-8")
    data = build(source)
    assert data["hybrid_confirmations"] == 0
    for split in data["splits"].values():
        for row in split.values():
            assert row["first"] == row["confirmed"]
