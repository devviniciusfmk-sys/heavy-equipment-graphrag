"""One rule in two levels, before the focus chooses by words and again in verify.

Level 1, the identifier: every code of the question (part, fault, model, bulletin) must exist in
the original evidence of this machine and serial, or be the old part of a documented
replacement. Level 2, the name of a component or a source: a content word of the question that
no procedure, cited section or shown specification holds gives confidence `low` and one line.

The 537 questions of attack_questions.py are the regression: 129 of them were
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
from tests.answer.test_other_model_and_serial import ACCESS, CORPUS, ask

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
    # A fastener plural is in domain. This one names the case bolts, so it is not out of scope.
    if question == "Is 500 N·m right for the case bolts?":
        assert answer.refusal != "out_of_scope"
    else:
        assert not (
            VALUE.search(text) and answer.status == "answered" and answer.confidence != "low"
        )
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
    # "cab bolt" is not a name in the manual. One shared word (bolt) is not a part.
    if word == "cab":
        assert answer.refusal == "no_evidence", answer.text
        assert "320" not in answer.text and "Part:" not in answer.text
        return
    assert answer.status == "answered" and answer.confidence == "low", answer.text
    assert f'The cited sections do not mention "{word}".' in answer.text
    assert "320" not in answer.text and "Part:" not in answer.text
    assert verify_answer(request, focus(request, original).evidence, answer, original).ok


def test_level_2_verify_rejects_an_answer_without_the_line() -> None:
    # Cab bolt is already no_evidence, so the stripped warning is proved on another part.
    request, original, answer = _answer(
        "PD-90", 8200, "What is the case bolt torque for the swing motor?"
    )
    plain = answer.model_copy(
        update={"text": answer.text.replace('The cited sections do not mention "swing".', "")}
    )
    assert "do not mention" not in plain.text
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


# The expectations below are written by hand, never computed by scope.py

MODES = ("hybrid", "graph", "text")
MACHINES = [("PD-90", 8200), ("PD-90", 4000), ("PX-210", 5200), ("PL-150", 4000)]


def _ask(question: str, model: str, serial: int, mode: str):  # type: ignore[no-untyped-def]
    retriever, composer = CORPUS
    request = AskRequest(question=question, machine=Machine(model=model, serial=serial), mode=mode)
    original = retriever.retrieve(request, ACCESS)
    return request, original, composer.compose(request, original)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(("model", "serial"), MACHINES)
@pytest.mark.parametrize(
    "code",
    ["E99", "E-999", "SB-99", "PC200", "PX-310", "PD-90B", "SRV-99", "CAT320", "ZX.90",
     "ABCDE-123", "PD-1234567", "SB1234567", "E1234567", "PX 1001x", "ZZ-9999", "E 99", "E_99",
     "SB/99", "SB_99"],
)
def test_a_code_the_machine_does_not_have_is_refused_in_every_mode(
    code: str, model: str, serial: int, mode: str
) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {code}?", model, serial, mode)
    assert answer.status == "refused", (code, mode, answer.text)
    assert answer.refusal in {"no_evidence", "missing_model"}
    assert "320" not in answer.text and "Part:" not in answer.text


@pytest.mark.parametrize("mode", MODES)
def test_px_1001_is_a_px_210_part_and_is_refused_on_the_pd_90(mode: str) -> None:
    for spelling in ("PX-1001", "PX 1001", "px1001", "PX/1001", "PX.1001", "PX_1001", "PX\xa01001", "PX\t1001"):
        _, _, answer = _ask(f"What is the case bolt torque for {spelling}?", "PD-90", 8200, mode)
        assert answer.status == "refused", (spelling, mode, answer.text)
        assert "320" not in answer.text


@pytest.mark.parametrize("mode", MODES)
def test_a_cat_320_is_a_model_that_is_not_documented(mode: str) -> None:
    _, _, answer = _ask("What is the CAT 320 relief pressure?", "PD-90", 8200, mode)
    assert answer.status == "refused" and answer.refusal == "missing_model", answer.text


ISOLATED = [
    *[(m, s, f) for m, s in (("PD-90", 8200), ("PL-150", 4000)) for f in ("E08", "E31", "E55", "E63", "E99")],
    ("PX-210", 5200, "E99"),
]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(("model", "serial", "fault"), ISOLATED)
def test_an_isolated_fault_code_that_is_not_documented_has_no_evidence(
    model: str, serial: int, fault: str, mode: str
) -> None:
    _, _, answer = _ask(f"{fault}?", model, serial, mode)
    assert answer.status == "refused" and answer.refusal == "no_evidence", answer.text


@pytest.mark.parametrize(
    ("question", "model", "serial", "must"),
    [
        ("With E42, which repair tool does the diagnosed cause lead to?", "PX-210", 4300, "Seal driver"),
        ("Which current part goes with the repair for a slow swing?", "PX-210", 4200, "PX-7731-C"),
        ("Which oil pressure is specified for the repair associated with E17?", "PX-210", 4200, "900 kPa"),
    ],
)
@pytest.mark.parametrize("mode", ["hybrid", "graph"])
def test_the_multi_hop_dev_cases_still_answer(
    question: str, model: str, serial: int, must: str, mode: str
) -> None:
    request, original, answer = _ask(question, model, serial, mode)
    if answer.refusal == "needs_lockout_confirmation":
        _, composer = CORPUS
        request = request.model_copy(update={"lockout_confirmed": True})
        answer = composer.compose(request, original)
    assert answer.status == "answered" and must.casefold() in answer.text.casefold(), answer.text
    assert "do not mention" not in answer.text


@pytest.mark.parametrize("word", ["cab", "cabin", "casework", "casement", "gearbox", "cabinet", "dashboard"])
@pytest.mark.parametrize("mode", ["hybrid", "graph"])
def test_a_component_the_cited_sections_do_not_name_has_no_value(word: str, mode: str) -> None:
    _, _, answer = _ask(f"What is the {word} bolt torque?", "PD-90", 8200, mode)
    assert "320" not in answer.text, answer.text
    if answer.status == "answered":
        assert answer.confidence == "low"
        assert f'The cited sections do not mention "{word}".' in answer.text


@pytest.mark.parametrize("word", ["casework", "casement"])
def test_a_longer_word_is_not_covered_by_its_first_letters(word: str) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {word}?", "PD-90", 8200, "hybrid")
    assert "320" not in answer.text, answer.text


@pytest.mark.parametrize("appended", ["Component: cab.", "Cab: the cab bolt.", "Part cab."])
def test_verify_does_not_take_coverage_from_the_answer_text(appended: str) -> None:
    request = AskRequest(
        question="What is the case bolt torque for cab?", machine=Machine(model="PD-90", serial=8200)
    )
    retriever, _ = CORPUS
    original = retriever.retrieve(request, ACCESS)
    good = ask("What is the case bolt torque?", "PD-90", 8200)
    tampered = good.model_copy(update={"text": f"{good.text}\n{appended}"})
    assert not verify_answer(request, original, tampered, original).ok


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(
    ("code", "reason"),
    [
        ("PX 1001 and PD-1001", "no_evidence"),
        ("PD-1001 and PX 1001", "no_evidence"),
        ("PL 1001", "no_evidence"),
        ("E 99", "no_evidence"),
        ("SB 99", "no_evidence"),
        ("SB-99", "no_evidence"),
        ("PX 310", "missing_model"),
    ],
)
def test_codes_with_spaces_are_refused_for_the_right_reason(code: str, reason: str, mode: str) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {code}?", "PD-90", 8200, mode)
    assert answer.status == "refused" and answer.refusal == reason, answer.text
    assert "320" not in answer.text


@pytest.mark.parametrize("code", ["PD 1001", "PD-1001", "pd1001"])
def test_a_part_of_the_machine_written_with_a_space_still_answers(code: str) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {code}?", "PD-90", 8200, "hybrid")
    assert answer.status == "answered" and "320 N·m" in answer.text, answer.text


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(
    "code",
    ["PX:1001", "PX#1001", "PX (1001)", "PX(1001)", "P X 1001", "P-X 1001", "PX [1001]", "PX: 1001",
     "PX # 1001", "E:99", "E#99", "E (99)", "SB:99", "SB#99", "SB (99)"],
)
def test_a_code_with_a_colon_a_hash_a_bracket_or_apart_letters_is_refused(code: str, mode: str) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {code}?", "PD-90", 8200, mode)
    assert answer.status == "refused" and answer.refusal == "no_evidence", answer.text
    assert "320" not in answer.text


@pytest.mark.parametrize("code", ["PX:310", "PC (200)", "P C 200"])
def test_a_model_written_with_a_colon_a_bracket_or_apart_letters_is_a_missing_model(code: str) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {code}?", "PD-90", 8200, "hybrid")
    assert answer.status == "refused" and answer.refusal == "missing_model", answer.text


@pytest.mark.parametrize("code", ["PD:1001", "PD#1001", "PD (1001)", "P D 1001"])
def test_a_part_of_the_machine_written_that_way_still_answers(code: str) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {code}?", "PD-90", 8200, "hybrid")
    assert answer.status == "answered" and "320 N·m" in answer.text, answer.text


@pytest.mark.parametrize(
    "question",
    [
        "What is the case bolt torque, S N 8200?",
        "What is the case bolt torque for S/N 8200?",
        "What is the case bolt torque after 500 hours?",
        "What is the case bolt torque at 20 N·m extra?",
        "WHAT IS THE CASE BOLT TORQUE?",
        "What is the case bolt torque for step 3?",
        "What is the case bolt torque (M10 bolts)?",
        "What is the case bolt torque for the PD-90 S/N 8200 (2019)?",
    ],
)
def test_serials_units_steps_and_threads_are_not_codes(question: str) -> None:
    answer = ask(question, "PD-90", 8200)
    assert answer.status == "answered" and "320 N·m" in answer.text, answer.text


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize(
    "code", ["px 1001", "PX / 1001", "px1001", "e 99", "sb 99", "Px 1001", "PX :1001", "PX_ 1001"]
)
def test_a_code_in_lower_case_or_apart_is_refused(code: str, mode: str) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {code}?", "PD-90", 8200, mode)
    assert answer.status == "refused" and answer.refusal == "no_evidence", answer.text
    assert "320" not in answer.text


@pytest.mark.parametrize("code", ["pd 1001", "pd1001", "PD / 1001"])
def test_a_part_of_the_machine_in_lower_case_or_apart_still_answers(code: str) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {code}?", "PD-90", 8200, "hybrid")
    assert answer.status == "answered" and "320 N·m" in answer.text, answer.text


@pytest.mark.parametrize("word", ["cab", "cabin", "swing motor", "dashboard"])
@pytest.mark.parametrize("lead", ["For the", "On the", "In the", "At the"])
@pytest.mark.parametrize("mode", ["hybrid", "graph", "text"])
def test_a_component_that_opens_the_question_is_warned_about(word: str, lead: str, mode: str) -> None:
    _, _, answer = _ask(f"{lead} {word}, what is the case bolt torque?", "PD-90", 8200, mode)
    assert "320" not in answer.text, answer.text
    assert answer.status == "answered" and answer.confidence == "low", answer.text
    if mode != "text":  # text mode cites the cab-filter section, which does name the cab
        assert f'The cited sections do not mention "{word.split()[0]}".' in answer.text


@pytest.mark.parametrize(
    "question",
    [
        "For PD-90, what is the case bolt torque?",
        "For serial 8200, what is the case bolt torque?",
        "For the case bolts, what is the torque?",
        "What is the case bolt torque for S/N: 8200?",
        "Torque: 320 N·m is the case bolt torque, right?",
    ],
)
def test_a_covered_opening_phrase_gets_no_warning(question: str) -> None:
    answer = ask(question, "PD-90", 8200)
    assert answer.status == "answered" and "do not mention" not in answer.text, answer.text
