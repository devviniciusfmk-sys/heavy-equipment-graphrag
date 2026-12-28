"""Focused regressions for the evaluation harness, independent of blocks B and C."""
from pathlib import Path

import pytest

from equip.schemas import (
    Answer,
    AskRequest,
    Citation,
    EvalCase,
    GraphPath,
    Machine,
    PathStep,
    SectionHit,
)

from .caseset import load_cases
from .fixture import EmptyRetriever
from .graders import grade, includes_path, mentions, normalize
from .run import reserve_round


@pytest.mark.parametrize(("text", "expected"), [
    ("245.0 N m", True), ("245,00N·m", True), ("1245 N·m", False),
    ("1.245 N·m", False), ("-245 N·m", False),
])
def test_quantity_token(text: str, expected: bool) -> None:
    assert mentions(normalize(text), "245 N·m") is expected


def test_part_token() -> None:
    assert not mentions(normalize("PX-7731-CA"), "PX-7731-C")


def test_path_cannot_bridge_a_disconnected_edge() -> None:
    def edge(src: str, dst: str) -> PathStep:
        return PathStep(edge_id=1, src=src, dst=dst, rel="r", section_id="s",
                        model="PX-210", serial_from=1)
    broken = GraphPath(steps=[edge("a", "b"), edge("x", "c")], ends_at="c")
    assert not includes_path(broken, ["a", "b", "c"])
    connected = GraphPath(steps=[edge("q", "a"), edge("a", "b"), edge("b", "c")], ends_at="c")
    assert includes_path(connected, ["a", "b", "c"])
    assert not includes_path(connected, ["c", "b", "a"])


def test_a_quote_can_leak_a_forbidden_value_even_when_refused() -> None:
    case = next(row for row in load_cases("dev") if row.id == "serial_break-01")
    evidence = EmptyRetriever().retrieve(AskRequest(question=case.question, machine=case.machine), [])
    answer = Answer(status="refused", text="Insufficient evidence.", refusal="no_evidence",
                    citations=[Citation(section_id="unrelated", quote="Torque is 245.0 Nm.")],
                    composer="template", latency_ms=0)
    result = grade(case, "hybrid", evidence, answer)
    assert result.forbidden == ["245 N·m"]
    assert result.refused and not result.should_refuse and not result.correct


def test_sixth_rank_does_not_count_as_recall() -> None:
    case = load_cases("dev")[0]
    request = AskRequest(question=case.question, machine=case.machine)
    evidence = EmptyRetriever().retrieve(request, [])
    keys = ["irrelevant"] * 5 + case.expected_sections
    evidence.sections = [SectionHit(section_id=key, heading="Manual", body="Sample",
                                    score=1, found_by=["keyword"]) for key in keys]
    answer = Answer(status="refused", text="No evidence.", refusal="no_evidence",
                    composer="template", latency_ms=0)
    score = grade(case, "text", evidence, answer)
    assert (score.sections_found, score.sections_expected) == (0, 1)


def test_incorrect_refusal_reason_fails() -> None:
    case = next(row for row in load_cases("dev") if row.expected_refusal == "missing_serial")
    request = AskRequest(question=case.question, machine=Machine(model="PX-210"))
    evidence = EmptyRetriever().retrieve(request, [])
    answer = Answer(status="refused", text="Unknown model.", refusal="unknown_machine",
                    composer="template", latency_ms=0)
    assert not grade(case, "hybrid", evidence, answer).refusal_ok


def test_round_reservation_is_single_use(tmp_path: Path) -> None:
    reserve_round(tmp_path, 1, "all", "fixture", "example")
    with pytest.raises(FileExistsError):
        reserve_round(tmp_path, 1, "all", "fixture", "example")
    with pytest.raises(ValueError):
        reserve_round(tmp_path, 3, "all", "fixture", "example")
    with pytest.raises(ValueError):
        reserve_round(tmp_path, 4, "all", "fixture", "example")


def test_path_uses_the_requested_machine_and_exclusive_upper_bound() -> None:
    edge = PathStep(edge_id=1, src="a", dst="b", rel="r", section_id="s",
                    model="PX-210", serial_from=1, serial_to=5000)
    path = GraphPath(steps=[edge], ends_at="b")
    assert includes_path(path, ["a", "b"], Machine(model="PX-210", serial=4999))
    assert not includes_path(path, ["a", "b"], Machine(model="PX-210", serial=5000))
    assert not includes_path(path, ["a", "b"], Machine(model="PL-150", serial=4999))


@pytest.mark.parametrize(("value", "quotes", "ok"), [
    pytest.param("210 N·m", ["Before serial 5000 the seal torque is 210 N·m."], True,
                 id="210-with-serial-bound"),
    pytest.param("585 N·m", ["Late-series torque is 585.0 Nm."], True, id="585-normalized"),
    pytest.param("210 N·m", ["Before serial 5000 use the seal procedure."], False,
                 id="210-absent"),
    pytest.param("585 N·m", ["Use the late-series sprocket procedure."], False,
                 id="585-absent"),
    pytest.param("585 N·m", ["The rating is 585 kPa."], False, id="wrong-unit"),
    pytest.param("585 N·m", ["The rating is 0.585 N·m."], False, id="decimal-fragment"),
    pytest.param("585 N·m", ["The rate is 585 N·m/s."], False, id="compound-unit"),
    pytest.param("210 N·m and 2 MPa", ["Torque is 210 N·m, pressure is 2 mPa."], False,
                 id="different-pressure-prefixes"),
    pytest.param("210 N·m", ["Serial 210 uses a 585 N·m limit."], False, id="wrong-pair"),
    pytest.param("585 N·m", ["The value is 585", "N·m is the unit."], False, id="split-quotes"),
    pytest.param("210 N·m", ["The rating is -210 N·m."], False, id="signed-number"),
    pytest.param("210 N·m", ["The rating is 1 210 N·m."], False, id="larger-number"),
    pytest.param("210 N·m and 585 kPa", ["The torque is 210 N·m."], False,
                 id="uncited-extra-pressure"),
    pytest.param("210 N·m and 585 kPa", ["The torque is 210 N·m.", "Pressure is 585 kPa."],
                 True, id="different-quotes"),
])
def test_citations_cover_each_measurement(value: str, quotes: list[str], ok: bool) -> None:
    machine = Machine(model="PX-210", serial=4200)
    case = EvalCase(id="citation", split="dev", group="single_hop", question="What is the rating?",
                    machine=machine, expected_sections=["manual#rating"],
                    must_state=[value.split(" and ")[0]])
    evidence = EmptyRetriever().retrieve(AskRequest(question=case.question, machine=machine), [])
    answer = Answer(status="answered", text=value, composer="template", latency_ms=0,
                    citations=[Citation(section_id="manual#rating", quote=q) for q in quotes])
    result = grade(case, "hybrid", evidence, answer)
    assert result.value_ok
    assert result.citations_ok is ok
    assert result.correct is ok


@pytest.mark.parametrize("field", ["safety", "confidence_reasons"])
def test_uncited_measurement_in_explanations_fails(field: str) -> None:
    case = next(row for row in load_cases("dev") if row.expected_refusal == "missing_serial")
    request = AskRequest(question=case.question, machine=case.machine)
    answer = Answer(status="refused", text="Serial required.", composer="template", latency_ms=0,
                    refusal="missing_serial")
    getattr(answer, field).append("The pressure is 120 kPa.")
    result = grade(case, "hybrid", EmptyRetriever().retrieve(request, []), answer)
    assert result.refusal_ok
    assert not result.citations_ok
    assert not result.correct
