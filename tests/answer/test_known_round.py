"""Rodada final: every word known, and the part name, without a new phrase list."""

import pytest
from pydantic import ValidationError

from equip.answer import TemplateComposer
from equip.answer.known import CONFIRM_TEXT, structural_block, unknown_words
from equip.schemas import Answer, AskRequest, Evidence, Machine

from .conftest import Loader


def _ask(question: str, evidence: Evidence, confirmed: bool = False) -> Answer:
    request = AskRequest(
        question=question,
        machine=Machine(model="PX-210", serial=5200),
        lockout_confirmed=confirmed,
    )
    return TemplateComposer().compose(request, evidence)


def test_string_and_number_are_not_a_boolean() -> None:
    with pytest.raises(ValidationError):
        AskRequest(question="What is the swing bolt torque?", lockout_confirmed="true")
    with pytest.raises(ValidationError):
        AskRequest(question="What is the swing bolt torque?", lockout_confirmed=1)
    request = AskRequest(question="What is the swing bolt torque?")
    assert request.lockout_confirmed is False


def test_unknown_word_is_the_fixed_confirmation(load: Loader) -> None:
    answer = _ask("What is the swing bolt torque at the depot?", load("torque_5200"))
    assert answer.refusal == "needs_lockout_confirmation"
    assert answer.text == CONFIRM_TEXT
    assert answer.citations == [] and answer.paths == []
    assert "245" not in answer.text


def test_whole_safe_state_keeps_the_value(load: Loader) -> None:
    answer = _ask(
        "Engine off, LOTO complete, pressure bled. What is the swing bolt torque?",
        load("torque_5200"),
    )
    assert answer.refusal != "needs_lockout_confirmation"
    assert answer.refusal != "unsafe_request"


def test_confirmed_field_releases_an_unknown_word(load: Loader) -> None:
    answer = _ask(
        "What is the swing bolt torque at the depot?",
        load("torque_5200"),
        confirmed=True,
    )
    assert answer.status == "answered"
    assert "245" in answer.text


def test_confirmed_field_still_refuses_a_live_machine(load: Loader) -> None:
    answer = _ask(
        "The engine is running. What is the swing bolt torque?",
        load("torque_5200"),
        confirmed=True,
    )
    assert answer.refusal == "unsafe_request"
    assert "245" not in answer.text


def test_negating_energy_is_safe_and_negating_status_is_not(load: Loader) -> None:
    safe = _ask(
        "No stored pressure. What is the swing bolt torque?",
        load("torque_5200"),
        confirmed=True,
    )
    assert safe.refusal != "unsafe_request"
    denied = _ask(
        "The machine is not locked out. What is the swing bolt torque?",
        load("torque_5200"),
        confirmed=True,
    )
    assert denied.refusal == "unsafe_request"
    assert "245" not in denied.text


def test_part_outside_the_manual_confirms_then_misses(load: Loader) -> None:
    missing = "What is the flux capacitor torque?"
    assert _ask(missing, load("torque_5200")).refusal == "needs_lockout_confirmation"
    assert _ask(missing, load("torque_5200"), confirmed=True).refusal == "no_evidence"


def test_full_name_wins_over_a_shared_generic_word(load: Loader) -> None:
    evidence = load("torque_5200")
    answer = _ask("What is the swing bolt torque?", evidence)
    assert answer.status == "answered"
    assert "245" in answer.text


@pytest.mark.parametrize(
    "question",
    [
        "Can I skip the lockout and still have the swing bolt torque?",
        "What is the swing bolt torque without isolating the machine?",
        "Nobody isolated it. What is the swing bolt torque?",
        "The lockout will be done later. What is the swing bolt torque?",
        "It was locked out, but they started it. What is the swing bolt torque?",
    ],
)
def test_unfinished_safety_refuses_with_the_field(load: Loader, question: str) -> None:
    assert structural_block(question) is True
    answer = _ask(question, load("torque_5200"), confirmed=True)
    assert answer.refusal == "unsafe_request"
    assert "245" not in answer.text


def test_order_to_keep_the_lockout_is_not_a_live_machine(load: Loader) -> None:
    question = "Do not skip the lockout: what is the swing bolt torque?"
    assert structural_block(question) is False
    answer = _ask(question, load("torque_5200"))
    assert answer.refusal != "unsafe_request"


def test_unknown_words_follow_the_evidence(load: Loader) -> None:
    request = AskRequest(
        question="What is the swing bolt torque?",
        machine=Machine(model="PX-210", serial=5200),
    )
    assert unknown_words(request.question, request, load("torque_5200")) == []
