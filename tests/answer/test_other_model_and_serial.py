"""Questions about another model or serial, and answers without content.

1. A known model in the question that is not the model of the request: `missing_model`, before
   the focus. Only the model of the request leaves the focus word count.
2. A serial or serial range written in the question that excludes the serial of the request:
   `missing_serial` (before N is serial < N, from N is serial >= N).
3. An answer with no content (only the machine header) is `no_evidence`, in the composer and
   in verify. PX-7731-C asked about a PD-90 is one.
4. A torque or pressure asked for a serial that has no value: one short sentence says so, the
   tools, the part, the sources and the warnings stay.

REAL = the corpus in data/ read by from_corpus() (memory retrieval).
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import pytest

from equip.answer import verify
from equip.answer.focus import _question_words, focus
from equip.answer.refusal import DEFAULT_KNOWN_MODELS, early, other_models, serial_excluded
from equip.answer.verify import enforce, has_content
from equip.integration import from_corpus
from equip.schemas import Answer, AskRequest, Citation, Evidence, Machine

ROOT = Path(__file__).parent.parent.parent
ACCESS = ["public", "dealer"]
MODELS = ["PX-210", "PL-150", "PD-90"]
PAIRS = [(a, b) for a in MODELS for b in MODELS if a != b]


def _load() -> tuple[Any, Any]:
    here = Path.cwd()
    os.chdir(ROOT)
    try:
        return from_corpus()
    finally:
        os.chdir(here)


CORPUS = _load()


def empty(model: str, serial: int | None) -> Evidence:
    return Evidence(
        route="lookup",
        machine=Machine(model=model, serial=serial),
        sections=[],
        paths=[],
        facts=[],
        truncated=False,
    )


def ask(
    question: str, model: str, serial: int | None, *, lockout_confirmed: bool = False
) -> Answer:
    retriever, composer = CORPUS
    request = AskRequest(
        question=question,
        machine=Machine(model=model, serial=serial),
        lockout_confirmed=lockout_confirmed,
    )
    answer: Answer = composer.compose(request, retriever.retrieve(request, ACCESS))
    # A safe question with an unknown word confirms. The field then releases that one question.
    if answer.refusal == "needs_lockout_confirmation" and not lockout_confirmed:
        request = request.model_copy(update={"lockout_confirmed": True})
        answer = composer.compose(request, retriever.retrieve(request, ACCESS))
    return answer


def spellings(model: str) -> list[str]:
    letters, digits = model.split("-")
    return [model, f"{letters}{digits}", model.lower(), f"{letters} {digits}"]


# 1. other model ---------------------------------------------------------------------------


@pytest.mark.parametrize("asked,machine", PAIRS)
@pytest.mark.parametrize("what", ["relief pressure", "case bolt torque", "return filter pressure"])
def test_six_swapped_pairs_refuse_missing_model(asked: str, machine: str, what: str) -> None:
    for written in spellings(asked):
        a = ask(f"What is the {written} {what}?", machine, 8200)
        assert (a.status, a.refusal) == ("refused", "missing_model"), (written, machine)
        assert a.citations == [] and a.paths == []


@pytest.mark.parametrize("asked,machine", PAIRS)
def test_both_models_in_the_question_refuse(asked: str, machine: str) -> None:
    for written in spellings(asked):
        for q in (
            f"What are the {machine} and {written} relief pressure?",
            f"Compare {written} and {machine} relief pressure",
        ):
            a = ask(q, machine, 4200)
            assert (a.status, a.refusal) == ("refused", "missing_model"), q


@pytest.mark.parametrize("model", MODELS)
def test_own_model_in_any_spelling_still_answers(model: str) -> None:
    for written in spellings(model):
        a = ask(f"What is the {written} relief pressure?", model, 4200 if model != "PD-90" else 1)
        assert a.status == "answered", (written, a.text)


@pytest.mark.parametrize("asked,machine", PAIRS)
def test_part_codes_of_another_line_are_not_models(asked: str, machine: str) -> None:
    code = asked.split("-")[0] + "-1005"
    own = asked.split("-")[0] + "-7731-C"
    assert other_models(f"Which part is {code}?", machine, DEFAULT_KNOWN_MODELS) == []
    assert other_models(f"Which part is {own}?", machine, DEFAULT_KNOWN_MODELS) == []
    assert other_models(f"Which part is {asked}01?", machine, DEFAULT_KNOWN_MODELS) == []
    assert other_models(f"Which part is {asked}-A?", machine, DEFAULT_KNOWN_MODELS) == []
    a = ask(f"Which part is {code}?", machine, 1)
    assert a.refusal != "missing_model"


def test_the_refusal_is_decided_before_the_focus() -> None:
    request = AskRequest(
        question="What is the PX-210 relief pressure?", machine=Machine(model="PD-90", serial=8200)
    )
    decision = early(request)
    assert decision is not None and decision.reason == "missing_model"
    # the focus no longer cleans another model away: its words stay content words
    words = _question_words(request.question, {"PD-90"})
    assert {"px", "210", "relief"} <= words
    assert focus(request, empty("PD-90", 8200)).reason == "text_only"


def test_order_of_refusals_is_kept() -> None:
    def reason(q: str, model: str, serial: int | None) -> str | None:
        d = early(AskRequest(question=q, machine=Machine(model=model, serial=serial)))
        return d.reason if d else None

    assert reason("Can I bypass the lockout on the PX-210?", "PD-90", 1) == "unsafe_request"
    assert reason("Write a poem about the weather", "PD-90", 1) == "out_of_scope"
    assert reason("What is the PX-210 relief pressure?", "", 1) == "missing_model"
    assert reason("What is the PX-210 relief pressure?", "ZZ-1", 1) == "unknown_machine"
    assert reason("What is the PX-210 relief pressure?", "PD-90", 1) == "missing_model"
    assert reason("What is the PD-90 relief pressure?", "PD-90", 1) is None


# 2. serial --------------------------------------------------------------------------------

SERIAL_CASES = [
    # (question, serial, excluded)
    ("What is the track tension before serial 8000?", 7999, False),
    ("What is the track tension before serial 8000?", 8000, True),
    ("What is the track tension before serial 8000?", 8200, True),
    ("What is the track tension before serial 8000?", 1, False),
    ("What is the track tension from serial 8000?", 7999, True),
    ("What is the track tension from serial 8000?", 8000, False),
    ("What is the track tension from serial 8000?", 8200, False),
    ("What is the track tension from serial 8000?", 1, True),
    ("track tension serial 8200", 8200, False),
    ("track tension serial 8200", 1, True),
    ("track tension on serial number 8200", 8200, False),
    ("track tension on serial number 8200", 8201, True),
    ("track tension for serial #5000", 5000, False),
    ("torque below serial 5000", 4999, False),
    ("torque below serial 5000", 5000, True),
    ("torque under serial 5000", 5000, True),
    ("torque prior to serial 5000", 4999, False),
    ("torque after serial 7999", 8000, False),
    ("torque after serial 7999", 7999, True),
    ("torque starting at serial 8000", 8000, False),
    ("torque starting at serial 8000", 7999, True),
    ("torque for serials 1 to 7999", 7999, False),
    ("torque for serials 1 to 7999", 8000, True),
    ("torque between serial 1 and 7999", 1, False),
    ("torque between serial 1 and 7999", 8200, True),
    ("torque for serial 8000 and later", 8200, False),
    ("torque for serial 8000 and later", 7999, True),
    ("torque for serial 7999 and earlier", 7999, False),
    ("torque for serial 7999 and earlier", 8000, True),
    ("torque up to serial 7999", 7999, False),
    ("torque up to serial 7999", 8000, True),
    ("torque up to but not including serial 8000", 7999, False),
    ("torque up to but not including serial 8000", 8000, True),
    # numbers that are not serials stay out of it
    ("swing torque before 5000", 8200, False),
    ("PD-90 relief pressure 22000 kPa", 8200, False),
    ("Which part is PD-1005?", 8200, False),
    ("torque from 5000 N·m", 1, False),
    ("no serial written here", 8200, False),
]


@pytest.mark.parametrize("question,serial,excluded", SERIAL_CASES)
def test_serial_in_the_question_against_the_serial_of_the_request(
    question: str, serial: int, excluded: bool
) -> None:
    assert serial_excluded(question, serial) is excluded


def test_a_request_without_serial_is_left_to_the_missing_serial_rule() -> None:
    assert serial_excluded("track tension before serial 8000", None) is False


@pytest.mark.parametrize(
    "question,serial,value",
    [
        ("What is the PD-90 track tension before serial 8000?", 1, "2800"),
        ("What is the PD-90 track tension before serial 8000?", 7999, "2800"),
        ("What is the PD-90 track tension from serial 8000?", 8000, "3100"),
        ("What is the PD-90 track tension from serial 8000?", 8200, "3100"),
        ("What is the PD-90 track tension on serial 8200?", 8200, "3100"),
    ],
)
def test_valid_serial_limits_answer_with_the_value(question: str, serial: int, value: str) -> None:
    a = ask(question, "PD-90", serial)
    assert a.status == "answered", a.text
    assert value in a.text


@pytest.mark.parametrize(
    "question,serial",
    [
        ("What is the PD-90 track tension before serial 8000?", 8200),
        ("What is the PD-90 track tension before serial 8000?", 8000),
        ("What is the PD-90 track tension from serial 8000?", 1),
        ("What is the PD-90 track tension from serial 8000?", 7999),
        ("What is the PD-90 track tension on serial 8200?", 1),
        ("What is the PD-90 relief pressure for serials 1 to 7999?", 8200),
    ],
)
def test_serial_outside_the_written_limit_refuses_missing_serial(question: str, serial: int) -> None:
    a = ask(question, "PD-90", serial)
    assert (a.status, a.refusal) == ("refused", "missing_serial")
    assert a.citations == [] and a.paths == []


# 3. no content ----------------------------------------------------------------------------


@pytest.mark.parametrize("serial", [1, 8200])
def test_part_of_another_line_is_no_evidence(serial: int) -> None:
    for model, code in (("PD-90", "PX-7731-C"), ("PL-150", "PX-7731-C"), ("PD-90", "PX-7731-A")):
        a = ask(f"Which part is {code}?", model, serial)
        assert (a.status, a.refusal) == ("refused", "no_evidence"), (model, code, a.text)


def test_the_part_of_the_right_line_still_answers() -> None:
    a = ask("Which part is PX-7731-C?", "PX-210", 1)
    assert a.status == "answered" and "PX-7731-C" in a.text


def _answered(text: str, safety: list[str] | None = None) -> Answer:
    return Answer(
        status="answered",
        text=text,
        safety=safety or [],
        citations=[Citation(section_id="parts-catalog#index", quote="Swing seal kit C current")],
        confidence="medium",
        composer="template",
        latency_ms=0,
    )


@pytest.mark.parametrize("text", ["PD-90, serial 1.", "PD-90, serial 1.\n", "PD-90, serial 1.\n ", "PD-90."])
def test_verify_defends_the_header_only_answer(text: str) -> None:
    request = AskRequest(question="Which part is PX-7731-C?", machine=Machine(model="PD-90", serial=1))
    evidence = empty("PD-90", 1)
    answer = _answered(text)
    assert has_content(answer) is False
    assert "no_content" in {v.code for v in verify(request, evidence, answer).violations}
    out = enforce(request, evidence, answer)
    assert (out.status, out.refusal) == ("refused", "no_evidence")
    assert out.citations == []


def test_content_is_kept() -> None:
    assert has_content(_answered("PD-90, serial 1.\nPart: PD-1005.")) is True
    assert has_content(_answered("PD-90, serial 1.", safety=["Safety: hydraulic lockout."])) is True
    assert has_content(_answered("Current part: PX-7731-C.")) is True


# 4. no value for the serial ---------------------------------------------------------------


def test_no_value_for_the_serial_says_so_and_keeps_the_rest() -> None:
    a = ask("What is the cutting edge bolt torque?", "PD-90", 8200)
    assert a.status == "answered"
    lines = a.text.splitlines()
    assert "No torque value is listed for serial 8200." in lines
    assert len(lines[-1]) < 60
    assert "Tools: edge wrench." in lines and "Part: PD-2702." in lines
    assert "Procedure: replace cutting edge." in lines
    assert a.safety == ["Safety: hydraulic lockout."]
    assert "service-manual-pd90#edge-bolt" in {c.section_id for c in a.citations}
    assert not re.search(r"\d+\s*(N·m|kPa)", a.text)


def test_the_sentence_is_only_for_a_missing_value() -> None:
    # a value exists: no sentence
    a = ask("What is the PD-90 case bolt torque?", "PD-90", 8200)
    assert "No torque value" not in a.text and "320 N·m" in a.text
    # not a question about a value: no sentence
    a = ask("Which part replaces the cutting edge?", "PD-90", 8200)
    assert "No torque value" not in a.text and "No pressure value" not in a.text
    # the conflict stays a conflict where the two values apply
    a = ask("What is the cutting edge bolt torque?", "PD-90", 1)
    assert a.refusal == "conflicting_sources"


# 31 parts, no exception --------------------------------------------------------------------


def _part_edges() -> list[tuple[str, str, str, str, str, str]]:
    store = CORPUS[0].store
    seen: dict[str, tuple[str, str, str, str, str, str]] = {}
    for e in sorted(store.edges):
        if e[1] == "USES_PART" and store.sections[e[5]].status == "current":
            seen.setdefault(e[2], e)
    return list(seen.values())


PART_EDGES = _part_edges()


def test_the_corpus_has_31_current_parts() -> None:
    assert len(PART_EDGES) == 31


@pytest.mark.parametrize("edge", PART_EDGES, ids=[e[2] for e in PART_EDGES])
def test_each_current_part_answers_on_its_own_model(edge: tuple[str, ...]) -> None:
    _src, _rel, dst, model, span, _sid = edge
    code = dst.split(":", 1)[1]
    serial = int(re.match(r"[\[(](\d+),", span).group(1))  # type: ignore[union-attr]
    for written in spellings(model):
        a = ask(f"Which part is {code} on the {written}?", model, serial)
        assert a.status == "answered", (code, written, a.text)
        assert code in a.text and a.citations


@pytest.mark.parametrize("edge", PART_EDGES, ids=[e[2] for e in PART_EDGES])
def test_each_part_on_another_model_never_answers(edge: tuple[str, ...]) -> None:
    _src, _rel, dst, model, _span, _sid = edge
    code = dst.split(":", 1)[1]
    for other in MODELS:
        if other == model:
            continue
        a = ask(f"Which part is {code}?", other, 1)
        assert a.status == "refused", (code, other, a.text)
        assert a.refusal in {"no_evidence", "missing_model"}
