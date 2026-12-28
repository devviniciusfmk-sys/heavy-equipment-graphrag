"""Exercise the report command with generated observations; no evaluation cases are read."""

from pathlib import Path

import pytest
from evals.caseset import GROUPS, Split
from evals.graders import Grade
from evals.results import MODES, Observation, Run
from scripts.dev_report import DEFAULT_INPUT, END, START, main

from equip.schemas import Answer

EN = Path("README.md")
PT = Path("README.pt-BR.md")


def sample(split: Split = "dev") -> Run:
    observations = []
    groups = [group for group, count in GROUPS.items() for _ in range(count)]
    selected = groups if split == "all" else groups[:20]
    for index, group in enumerate(selected):
        for mode in MODES:
            refuse = index == 0
            correct = refuse or mode != "text"
            grade = Grade(id=f"synthetic-{index}", split="dev" if index < 20 else "test",
                          group=group, mode=mode, sections_found=int(correct), sections_expected=1,
                          path_ok=None, value_ok=None, forbidden=[], should_refuse=refuse,
                          refused=refuse, refusal_ok=True, citations_ok=correct, confidence=None,
                          correct=correct)
            answer = Answer(status="refused" if refuse else "answered", text="Synthetic response",
                            composer="template", latency_ms=0)
            observations.append(Observation(grade=grade, ranked_sections=[], answer=answer))
    return Run(backend="integrated", split=split, round=1 if split == "all" else None,
               timestamp="2026-01-01", commit="1234abc", machine="synthetic host",
               cases_sha256="fixture", observations=observations)


@pytest.fixture
def source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("REPORT_JSON", raising=False)
    for path, newline in ((EN, "\n"), (PT, "\r\n")):
        path.write_bytes(newline.join(["before", START, "old table", END, "after"]).encode())
    result = Path(DEFAULT_INPUT)
    result.parent.mkdir(parents=True)
    result.write_text(sample().model_dump_json(), encoding="utf-8")
    return result


def test_tables_follow_the_saved_observations(source: Path) -> None:
    main()
    first = EN.read_bytes(), PT.read_bytes()
    assert b"| Text | 1/20 | 0.050 | 0/20 | 1/1 | 0/19 |" in first[0]
    assert "| Híbrido | 20/20 | 1.000 | 0/20 | 1/1 | 0/19 |".encode() in first[1]
    assert b"Split: `dev`" in first[0] and b"Conjunto: `dev`" in first[1]
    assert first[1].startswith(f"before\r\n{START}\r\n".encode())
    assert first[1].endswith(f"{END}\r\nafter".encode())
    assert b"\n" not in first[1].replace(b"\r\n", b"")
    assert source.with_name("report.md").read_text().startswith("# Evaluation report")
    main()
    assert (EN.read_bytes(), PT.read_bytes()) == first
    run = Run.model_validate_json(source.read_bytes())
    run.observations[3].grade.correct = True
    source.write_text(run.model_dump_json())
    main()
    assert "| Text | 2/20 |" in EN.read_text()
    assert "| Texto | 2/20 |" in PT.read_text()


@pytest.mark.parametrize("invalid", [START, END + "\n" + START, START + "\n" + START + "\n" + END])
def test_invalid_second_document_leaves_both_untouched(source: Path, invalid: str) -> None:
    PT.write_text(invalid)
    original = EN.read_bytes(), PT.read_bytes()
    with pytest.raises(ValueError, match="README.pt-BR.md"):
        main()
    assert (EN.read_bytes(), PT.read_bytes()) == original


def test_explicit_saved_combined_artifact(source: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    saved = Path("synthetic combined.json")
    saved.write_text(sample("all").model_dump_json())
    monkeypatch.setenv("REPORT_JSON", str(saved))
    main()
    assert "Split: `all`" in EN.read_text()
    assert "| Graph | 40/40 |" in EN.read_text()
    assert "| Grafo | 40/40 |" in PT.read_text()
    assert saved.with_name("report.md").is_file()
    assert not source.with_name("report.md").exists()


def test_fixture_and_incomplete_matrix_do_not_replace_readmes(source: Path) -> None:
    original = EN.read_bytes(), PT.read_bytes()
    run = sample()
    run.backend = "fixture"
    source.write_text(run.model_dump_json())
    with pytest.raises(SystemExit, match="integrated"):
        main()
    run.backend = "integrated"
    run.observations.pop()
    source.write_text(run.model_dump_json())
    with pytest.raises(ValueError, match="observations"):
        main()
    assert (EN.read_bytes(), PT.read_bytes()) == original


def test_wrong_machine_is_reported_and_still_fails_the_gate(source: Path) -> None:
    run = sample()
    hybrid = next(obs.grade for obs in run.observations if obs.grade.mode == "hybrid")
    hybrid.forbidden.append("synthetic forbidden value")
    hybrid.correct = False
    source.write_text(run.model_dump_json())
    with pytest.raises(SystemExit, match="forbidden hybrid output"):
        main()
    assert "| Hybrid | 19/20 | 1.000 | 1/20 |" in EN.read_text()
    assert "| Híbrido | 19/20 | 1.000 | 1/20 |" in PT.read_text()
