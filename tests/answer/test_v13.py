"""C v13: one rule in two levels, before the focus chooses by words and again in verify.

Level 1, the identifier: every code of the question (part, fault, model, bulletin) must exist in
the original evidence of this machine and serial, or be the old part of a documented
replacement. Level 2, the name of a component or a source: a content word of the question that
no procedure, cited section or shown specification holds gives confidence `low` and one line.

The 537 questions of the review (decisoes/ataque.py) are the regression: 129 of them were
answered with a value that has nothing to do with the question.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from equip.answer import scope
from equip.answer.focus import focus
from equip.answer.verify import verify as verify_answer
from equip.schemas import AskRequest, Machine
from tests.answer.attack_questions import OTHER, VALUE, build
from tests.answer.test_v11 import ACCESS, CORPUS, ask

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = build(ROOT)
LINE = re.compile(r'The cited sections do not mention "([^"]+)"\.')


def _answer(model: str, serial: int, question: str):  # type: ignore[no-untyped-def]
    retriever, composer = CORPUS
    request = AskRequest(question=question, machine=Machine(model=model, serial=serial))
    original = retriever.retrieve(request, ACCESS)
    return request, original, composer.compose(request, original)


def _missing(request: AskRequest, original) -> list[str]:  # type: ignore[no-untyped-def]
    have = scope.evidence_codes(original)
    return [c for c in scope.question_codes(request) if scope.compact(c) not in have]


def test_there_are_537_questions() -> None:
    assert len(QUESTIONS) == 537


@pytest.mark.parametrize(("kind", "model", "serial", "question"), QUESTIONS)
def test_the_537_questions_obey_the_two_levels(
    kind: str, model: str, serial: int, question: str
) -> None:
    request, original, answer = _answer(model, serial, question)
    text = answer.text
    assert not (VALUE.search(text) and answer.status == "answered" and answer.confidence != "low")
    if _missing(request, original):
        # level 1: a code the machine does not have is always refused
        assert answer.status == "refused", (question, text)
        assert answer.refusal in {"missing_model", "no_evidence", "out_of_scope"}
        assert not VALUE.search(text) and "Part:" not in text
        return
    words = scope.unmatched_words(request, answer, original)
    if answer.status == "answered" and question in OTHER[5:10] + (OTHER[12],):
        # level 2: low confidence, no value, and one line for each word
        assert answer.confidence == "low", (question, text)
        assert not VALUE.search(text) and "Part:" not in text
        assert not words or set(LINE.findall(text)) >= set(words)
        assert LINE.search(text), (question, text)
    assert verify_answer(request, original, answer, original).ok or answer.status == "refused"


@pytest.mark.parametrize(
    ("question", "reason"),
    [
        ("What is the case bolt torque for the PX-310?", "missing_model"),
        ("What is the case bolt torque on a PC200?", "missing_model"),
        ("What is the PX-210B case bolt torque?", "missing_model"),
        ("What is the case bolt torque in bulletin SB-99?", "no_evidence"),
        ("What is the case bolt torque for PL-1001?", "no_evidence"),
        ("Fault E99 on my machine, what torque applies to the case bolts?", "no_evidence"),
        ("What is the case bolt torque for ZZ-9999?", "no_evidence"),
    ],
)
def test_level_1_refuses_a_code_the_machine_does_not_have(question: str, reason: str) -> None:
    answer = ask(question, "PD-90", 8200)
    assert answer.status == "refused" and answer.refusal == reason, answer.text
    assert "320" not in answer.text


@pytest.mark.parametrize(
    ("question", "word"),
    [
        ("What is the cab bolt torque?", "cab"),
        ("What is the case bolt torque for the swing motor?", "swing"),
        ("What is the case bolt torque in the 2019 manual?", "2019"),
        ("What is the case bolt torque if I reuse old bolts?", "old"),
    ],
)
def test_level_2_says_what_the_cited_sections_do_not_mention(question: str, word: str) -> None:
    request, original, answer = _answer("PD-90", 8200, question)
    assert answer.status == "answered" and answer.confidence == "low", answer.text
    assert f'The cited sections do not mention "{word}".' in answer.text
    assert "320" not in answer.text and "Part:" not in answer.text
    assert verify_answer(request, focus(request, original).evidence, answer, original).ok


def test_level_2_verify_rejects_an_answer_without_the_line() -> None:
    request, original, answer = _answer("PD-90", 8200, "What is the cab bolt torque?")
    plain = answer.model_copy(
        update={"text": answer.text.replace('The cited sections do not mention "cab".', "")}
    )
    codes = {v.code for v in verify_answer(request, original, plain, original).violations}
    assert "component_not_in_sections" in codes
    good = ask("What is the case bolt torque?", "PD-90", 8200)
    request2 = AskRequest(
        question="What is the cab bolt torque?", machine=Machine(model="PD-90", serial=8200)
    )
    retriever, _ = CORPUS
    original2 = retriever.retrieve(request2, ACCESS)
    codes = {v.code for v in verify_answer(request2, original2, good, original2).violations}
    assert "component_not_in_sections" in codes


def test_level_1_verify_rejects_a_code_the_original_evidence_does_not_have() -> None:
    good = ask("What is the case bolt torque?", "PD-90", 8200)
    retriever, _ = CORPUS
    request = AskRequest(
        question="What is the case bolt torque for PL-1001?",
        machine=Machine(model="PD-90", serial=8200),
    )
    original = retriever.retrieve(request, ACCESS)
    codes = {v.code for v in verify_answer(request, original, good, original).violations}
    assert "unknown_identifier" in codes


def test_a_documented_replacement_keeps_answering() -> None:
    answer = ask("Which part replaces PX-7731-A?", "PX-210", 5200)
    assert answer.status == "answered", answer.text
    assert "PX-7731-C" in answer.text and "PX-7731-A" in answer.text
    assert ask("Which part replaces PX-7731-A?", "PD-90", 8200).status == "refused"


@pytest.mark.parametrize(("serial", "value"), [(8200, "3100 kPa"), (5000, "2800 kPa")])
@pytest.mark.parametrize("question", ["track tension for PD-1507", "What is the track tension for PD-1507?"])
def test_track_tension_for_a_part_shows_the_value(question: str, serial: int, value: str) -> None:
    answer = ask(question, "PD-90", serial)
    assert answer.status == "answered" and value in answer.text, answer.text


@pytest.mark.parametrize(
    ("model", "serial", "question"),
    [
        ("PD-90", 8200, "What is the case bolt torque?"),
        ("PD-90", 8200, "What is the PD-90 case bolt torque in the service manual?"),
        ("PX-210", 5200, "How do I adjust linkage?"),
        ("PX-210", 5200, "Which part is PX-7731-C?"),
        ("PL-150", 4000, "Arm pin PL-1103 torque?"),
    ],
)
def test_a_question_the_sections_cover_gets_no_warning(model: str, serial: int, question: str) -> None:
    answer = ask(question, model, serial)
    assert answer.status == "answered" and answer.confidence != "low", answer.text
    assert "do not mention" not in answer.text
