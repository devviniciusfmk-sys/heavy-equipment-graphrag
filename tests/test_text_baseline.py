"""Development-only examples for the integrated evaluation policy."""

import sys
from pathlib import Path

import pytest
from evals.fixture import RefusingComposer
from evals.graders import grade
from evals.report import gate, outcome_table, render
from evals.results import Run
from evals.run import main
from evals.text_baseline import EvaluationComposer, first_section

from equip.schemas import Answer, AskRequest, EvalCase, Evidence, Fact, Machine, SectionHit

MACHINE = Machine(model="PL-150", serial=6201)
QUESTION = "What torque is printed for this brake bracket?"
BODY = "Before serial 6000 the torque was 62 N·m. Later brackets use 81 N·m."


def hit(body: str, key: str = "manual#bracket") -> SectionHit:
    return SectionHit(section_id=key, heading="Bracket", body=body, score=1, found_by=["keyword"])


def request(question: str = QUESTION) -> AskRequest:
    return AskRequest(question=question, machine=MACHINE, mode="text")


def evidence(body: str) -> Evidence:
    return Evidence(
        route="lookup", machine=MACHINE, paths=[], truncated=False,
        sections=[hit(body), hit("The correct torque is 81 N·m.", "manual#later")],
        facts=[Fact(node_id="spec:later", kind="spec", name="Later bracket", value=81,
                    unit="N·m", section_id="manual#later")],
    )


@pytest.mark.parametrize(("question", "body", "expected"), [
    ("What pressure applies to this hose?", "Torque is 62 N·m. Pressure is 910 kPa.",
     "Pressure is 910 kPa."),
    ("Which part number goes on this bracket?", "Fit part PL-4932-R. Torque is 62 N·m.",
     "Fit part PL-4932-R."),
    ("Which tool fits the bracket?", "Order PL-4831. Use a socket wrench.",
     "Use a socket wrench."),
    ("How tight is the brake bracket?", "Serial 8120. Tighten to 79.5 Nm.",
     "Tighten to 79.5 Nm."),
])
def test_literal_extract(question: str, body: str, expected: str) -> None:
    answer = first_section(request(question), hit(body))
    assert answer.text == expected
    assert answer.confidence == "low" and not answer.paths
    assert [(c.section_id, c.quote) for c in answer.citations] == [("manual#bracket", expected)]


def test_empty_retrieval_misses_before_confirmation() -> None:
    """Before: an empty retrieval confirmed. After: no_evidence on both field states."""
    composer = EvaluationComposer(RefusingComposer())
    blank = Evidence(
        route="lookup", machine=MACHINE, paths=[], truncated=False, sections=[], facts=[]
    )
    question = "What is the torque for the ladder mounting bolt?"
    for confirmed in (False, True):
        asked = request(question).model_copy(update={"lockout_confirmed": confirmed})
        answer = composer.compose(asked, blank)
        assert answer.refusal == "no_evidence", confirmed
        assert "Confirm that the machine" not in answer.text
        assert answer.citations == []


def test_shared_words_and_homonyms_do_not_lend_another_part() -> None:
    composer = EvaluationComposer(RefusingComposer())
    body = "The swing seal torque is 210 N·m. The swing housing torque is 55 N·m."
    section = hit(body, "manual#swing").model_copy(update={"heading": "Swing seal"})
    data = Evidence(
        route="lookup", machine=MACHINE, paths=[], truncated=False, sections=[section],
        facts=[Fact(node_id="spec:seal", kind="spec", name="Swing seal", value=210,
                    unit="N·m", section_id="manual#swing")],
    )
    answer = composer.compose(request("What is the swing seal torque?"), data)
    assert answer.status == "answered", answer.text
    assert "210" in answer.text and "55" not in answer.text
    for confirmed in (False, True):
        missed = composer.compose(
            request("What is the swing bolt torque?").model_copy(update={"lockout_confirmed": confirmed}),
            data,
        )
        assert missed.refusal == "no_evidence", confirmed
        assert "210" not in missed.text and "55" not in missed.text
    coded = "PX-1001 torque is 260 N·m. PX-1002 torque is 55 N·m."
    coded_data = Evidence(
        route="lookup", machine=MACHINE, paths=[], truncated=False,
        sections=[hit(coded, "manual#bolts")], facts=[],
    )
    exact = composer.compose(request("What is the torque for PX-1001?"), coded_data)
    assert exact.status == "answered", exact.text
    assert "260" in exact.text and "55" not in exact.text


def test_part_absent_from_the_section_is_no_evidence() -> None:
    """A part the first section does not carry is no_evidence, with or without the field."""
    composer = EvaluationComposer(RefusingComposer())
    question = "What is the torque for the ladder mounting bolt?"
    data = evidence("The brake bracket takes 81 N·m.")
    for confirmed in (False, True):
        asked = request(question).model_copy(update={"lockout_confirmed": confirmed})
        answer = composer.compose(asked, data)
        assert answer.refusal == "no_evidence", confirmed
        assert "81" not in answer.text and "62" not in answer.text
        assert answer.citations == []


def test_same_folded_name_on_two_procedures_is_a_tie() -> None:
    from equip.answer.known import _longest

    assert _longest([("proc:a", ("case", "bolt")), ("proc:b", ("case", "bolt"))]) is None
    picked = _longest([("proc:a", ("case", "bolt")), ("proc:a", ("case", "bolts"))])
    assert picked is not None and picked[0] == "proc:a"


def test_no_fallback_to_another_section_or_graph_fact() -> None:
    composer = EvaluationComposer(RefusingComposer())
    answer = composer.compose(request(), evidence("The brake bracket has a serial stamp."))
    assert answer.refusal == "no_evidence" and not answer.citations
    assert first_section(request(), None).refusal == "no_evidence"
    graph_hit = hit(BODY).model_copy(update={"found_by": ["graph"]})
    assert first_section(request(), graph_hit).refusal == "no_evidence"


def test_request_checks_precede_extraction() -> None:
    unsafe = request("Can I bypass the lockout for brake service?")
    assert first_section(unsafe, hit(BODY)).refusal == "unsafe_request"
    missing = request().model_copy(update={"machine": Machine(model="PL-150")})
    assert first_section(missing, hit(BODY)).refusal == "missing_serial"


def test_outcome_and_strict_path_credit_are_distinct() -> None:
    case = EvalCase(id="bracket", split="dev", group="multi_hop", machine=MACHINE,
                    question=QUESTION, expected_sections=["manual#bracket"],
                    expected_path_nodes=["fault", "repair", "spec"], must_state=["81 N·m"])
    data = evidence("The brake bracket takes 81 N·m.")
    answer = first_section(request(), data.sections[0])
    row = grade(case, "text", data, answer)
    assert row.value_ok and row.citations_ok and not row.path_ok and not row.correct
    assert "| dev | text | 1/1 | 0/1 | 0/1 |" in outcome_table([row])


class SyntheticRetriever:
    def retrieve(self, request: AskRequest, access: list[str]) -> Evidence:
        assert access == ["public", "dealer"]
        return evidence(BODY)


class VerifiedOnly:
    def __init__(self) -> None:
        self.calls = {"graph": 0, "hybrid": 0}

    def compose(self, request: AskRequest, evidence: Evidence) -> Answer:
        self.calls[request.mode] += 1
        return RefusingComposer().compose(request, evidence)


def test_runner_counts_serial_mistakes_and_times_the_same_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    cases = [EvalCase(id=f"bracket-{i}", split="dev", group="serial_break", machine=MACHINE,
                      question=f"Bracket {i}: {QUESTION}", expected_sections=["manual#bracket"],
                      must_state=["81 N·m"], must_not_state=["62 N·m"]) for i in range(20)]
    verified = VerifiedOnly()
    module = sys.modules[__name__]
    monkeypatch.setattr(module, "build", lambda: (SyntheticRetriever(), verified), raising=False)
    monkeypatch.setattr("evals.run.load_cases", lambda split, directory: cases)
    output = tmp_path / "synthetic.json"
    monkeypatch.setattr(sys, "argv", ["evals.run", "--factory", f"{__name__}:build",
                                     "--split", "dev", "--benchmark", "--out", str(output)])
    main()
    run = Run.model_validate_json(output.read_bytes())
    assert run.text_policy == "first_section"
    assert verified.calls == {"graph": 220, "hybrid": 220}
    assert len(run.latency_ms["text"]) == 200
    text = [obs for obs in run.observations if obs.grade.mode == "text"]
    assert len(text) == 20
    for obs in text:
        # Before: needs_lockout_confirmation. After: the section does not name
        # "brake bracket", so the first answer is no_evidence.
        assert obs.answer.refusal == "no_evidence"
        assert "62" not in obs.answer.text and "81" not in obs.answer.text
        assert obs.grade.forbidden == [] and not obs.grade.correct
        assert obs.ranked_sections == ["manual#bracket", "manual#later"]
    assert "| dev | text | 0/20 | 0/20 | 0/20 |" in render(run)
    assert gate(run) == []
    hybrid = next(o.grade for o in run.observations if o.grade.mode == "hybrid")
    hybrid.forbidden.append("62 N·m")
    assert "forbidden hybrid output" in gate(run)[0]
    legacy = Run.model_validate(run.model_dump(exclude={"text_policy"}))
    assert "same verified template" in render(legacy)
