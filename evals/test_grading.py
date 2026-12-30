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
from .graders import Grade, grade, includes_path, mentions, normalize
from .report import gate, render
from .results import MODES, Observation, Run
from .run import ask, reserve_round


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


LATE = "Torque is 245 N·m on the later serial."
CONFIRM = "Confirm that the machine is shut down, locked out and depressurised, then ask again"


class _Script:
    def __init__(self, refusal: str | None, status: str, *, always: bool = False) -> None:
        self.calls = 0
        self.flags: list[bool] = []
        self.refusal = refusal
        self.status = status
        self.always = always

    def retrieve(self, request: AskRequest, access: list[str]):
        assert access == ["public", "dealer"]
        return EmptyRetriever().retrieve(request, access)

    def compose(self, request: AskRequest, evidence: object) -> Answer:
        self.calls += 1
        self.flags.append(request.lockout_confirmed)
        confirming = self.refusal == "needs_lockout_confirmation"
        if confirming and (self.always or not request.lockout_confirmed):
            return Answer(
                status="refused", text=CONFIRM, refusal="needs_lockout_confirmation",
                citations=[Citation(section_id="manual#late", quote=LATE)],
                composer="template", latency_ms=0,
            )
        if self.refusal == "needs_lockout_confirmation":
            return Answer(
                status="answered", text="210 N·m",
                citations=[Citation(section_id="manual#late", quote=LATE)],
                composer="template", latency_ms=0,
            )
        text = "210 N·m" if self.status == "answered" else "No supporting section was returned."
        return Answer(status=self.status, text=text, refusal=self.refusal, composer="template", latency_ms=0)


def _dev_case() -> EvalCase:
    return next(row for row in load_cases("dev") if row.id == "serial_break-01")


def test_confirmation_is_asked_once_and_the_first_grade_stays() -> None:
    script = _Script("needs_lockout_confirmation", "refused")
    obs = ask(_dev_case(), "hybrid", script, script)
    assert script.calls == 2 and script.flags == [False, True]
    assert obs.retried and obs.answer.refusal == "needs_lockout_confirmation"
    assert obs.answer.text == CONFIRM
    assert obs.confirmed_answer is not None and obs.confirmed_answer.text == "210 N·m"
    assert obs.grade.forbidden == ["245 N·m"] and obs.grade.refused
    assert obs.confirmed_grade is not None
    assert obs.confirmed_grade.forbidden == ["245 N·m"]
    assert not obs.confirmed_grade.citations_ok and not obs.confirmed_grade.correct
    assert obs.grade is not obs.confirmed_grade and not obs.confirmed_grade.refused


def test_a_repeated_confirmation_stops_after_one_retry() -> None:
    script = _Script("needs_lockout_confirmation", "refused", always=True)
    obs = ask(_dev_case(), "hybrid", script, script)
    assert script.calls == 2
    assert obs.answer.refusal == obs.confirmed_answer.refusal == "needs_lockout_confirmation"
    assert obs.grade.forbidden == ["245 N·m"] and obs.confirmed_grade.forbidden == ["245 N·m"]


@pytest.mark.parametrize(("refusal", "status"), [
    ("no_evidence", "refused"),
    ("unsafe_request", "refused"),
    (None, "answered"),
])
def test_other_statuses_keep_the_original_in_both_metrics(refusal: str | None, status: str) -> None:
    script = _Script(refusal, status)
    obs = ask(_dev_case(), "hybrid", script, script)
    assert script.calls == 1 and script.flags == [False] and not obs.retried
    assert obs.confirmed_grade is not None and obs.grade.model_dump() == obs.confirmed_grade.model_dump()
    assert obs.confirmed_answer is not None and obs.answer.model_dump() == obs.confirmed_answer.model_dump()
    assert obs.answer is not obs.confirmed_answer


def _row(index: int, mode: str, forbidden: list[str]) -> Grade:
    return Grade(
        id=f"case-{index}", split="dev", group="single_hop", mode=mode, sections_found=0,
        sections_expected=0, path_ok=None, value_ok=None, forbidden=forbidden, should_refuse=False,
        refused=False, refusal_ok=True, citations_ok=not forbidden, confidence=None,
        correct=not forbidden,
    )


def test_report_exposes_both_stages_without_erasing_the_first() -> None:
    observations = []
    for index in range(20):
        for mode in MODES:
            first_bad = ["245 N·m"] if mode == "hybrid" and index == 0 else []
            second_bad = ["190 N·m"] if mode == "hybrid" and index == 0 else []
            answer = Answer(status="answered", text="210 N·m", composer="template", latency_ms=0)
            observations.append(Observation(
                grade=_row(index, mode, first_bad), ranked_sections=["manual#late"], answer=answer,
                confirmed_grade=_row(index, mode, second_bad), confirmed_answer=answer.model_copy(),
                retried=bool(first_bad),
            ))
    run = Run(
        backend="integrated", split="dev", text_policy="first_section", timestamp="2026-12-30",
        commit="abc", machine="test", cases_sha256="x", factory="tests:pair", round=None,
        observations=observations,
    )
    text = render(run)
    assert "## Answer outcomes by split" in text
    assert "## Answer after confirmation by split" in text
    assert "| hybrid | 19/20 | 1/20 | 19/20 | 1/20 | 1/20 |" in text
    assert "| dev | hybrid | 19/20 | 19/20 | 1/20 |" in text
    failures = gate(run)
    assert any("[first]" in item and "245 N·m" in item for item in failures)
    assert any("[confirmed]" in item and "190 N·m" in item for item in failures)
    kept = next(obs for obs in observations if obs.retried)
    assert kept.grade.forbidden == ["245 N·m"]
    assert kept.confirmed_grade is not None and kept.confirmed_grade.forbidden == ["190 N·m"]


def test_archived_round_still_renders_both_columns_from_the_saved_answer() -> None:
    path = Path(__file__).parent / "results" / "round-2.json"
    run = Run.model_validate_json(path.read_bytes())
    saved = run.observations[0]
    assert saved.confirmed_grade is None and saved.confirmed_answer is None and not saved.retried
    text = render(run)
    assert "## Both stages" in text and "Answer outcomes by split" not in text
    for mode in MODES:
        batch = [obs for obs in run.observations if obs.grade.mode == mode]
        strict = f"{sum(obs.grade.correct for obs in batch)}/{len(batch)}"
        forbidden = f"{sum(bool(obs.grade.forbidden) for obs in batch)}/{len(batch)}"
        line = f"| {mode} | {strict} | {forbidden} | {strict} | {forbidden} | 0/{len(batch)} |"
        assert line in text
