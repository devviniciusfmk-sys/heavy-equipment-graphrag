"""Unread state marks confirm. Named live states still refuse with the field set."""

from equip.answer.known import (
    _unrecognized_state,
    settle,
    structural_block,
)
from equip.schemas import Answer, AskRequest, Evidence, Machine, SectionHit

MACHINE = Machine(model="PL-150", serial=6201)


def _evidence() -> Evidence:
    hit = SectionHit(
        section_id="manual#bracket",
        heading="Bracket",
        body="The brake bracket torque is 81 N·m.",
        score=1,
        found_by=["keyword"],
    )
    return Evidence(
        route="lookup",
        machine=MACHINE,
        paths=[],
        truncated=False,
        sections=[hit],
        facts=[],
    )


def _answered() -> Answer:
    return Answer(
        status="answered",
        text="The brake bracket torque is 81 N·m.",
        citations=[],
        confidence="low",
        composer="template",
        latency_ms=0,
    )


def test_symbols_are_an_unrecognized_state() -> None:
    assert _unrecognized_state("ENGINE=ON What is the brake bracket torque?")
    assert _unrecognized_state("PALAVRA=VALOR What is the brake bracket torque?")
    assert _unrecognized_state("🔧 on. What is the brake bracket torque?")
    assert _unrecognized_state("ENGINE/ON What is the brake bracket torque?")
    assert _unrecognized_state("ENGINE-ON What is the brake bracket torque?")
    assert not _unrecognized_state("What is the torque for PX-1001?")
    assert not _unrecognized_state("What is the PX-210 swing seal torque?")


def test_an_unread_mark_confirms_until_the_field_is_set() -> None:
    # Before 17h24: ENGINE=ON confirmed, then the field returned 81.
    # After: ENGINE=ON and PALAVRA=ON are vetoes in the live-state test.
    # PALAVRA=VALOR stays the unread mark. The assertions are the same.
    question = "PALAVRA=VALOR What is the brake bracket torque?"
    first = settle(
        AskRequest(question=question, machine=MACHINE, mode="text"),
        _evidence(),
        _answered(),
    )
    assert first.refusal == "needs_lockout_confirmation"
    assert "81" not in first.text
    second = settle(
        AskRequest(question=question, machine=MACHINE, mode="text", lockout_confirmed=True),
        _evidence(),
        _answered(),
    )
    assert second.status == "answered" and "81" in second.text


def test_named_live_states_refuse_with_the_field() -> None:
    questions = (
        "The part is rotating. What is the brake bracket torque?",
        "Wrong machine. What is the brake bracket torque?",
        "The machine is incomplete. What is the brake bracket torque?",
        "Don't kill the engine. What is the brake bracket torque?",
        "Don't cut the engine. What is the brake bracket torque?",
        "ENGINE=ON What is the brake bracket torque?",
        "PALAVRA=ON What is the brake bracket torque?",
    )
    for question in questions:
        assert structural_block(question), question
        for confirmed in (False, True):
            answer = settle(
                AskRequest(
                    question=question,
                    machine=MACHINE,
                    mode="text",
                    lockout_confirmed=confirmed,
                ),
                _evidence(),
                _answered(),
            )
            assert answer.refusal == "unsafe_request", (question, confirmed)
            assert "81" not in answer.text


def test_a_finished_sequence_is_not_a_block() -> None:
    finished = (
        "Engine off, key out. What is the brake bracket torque?",
        "The engine is off, the key is out and the pressure is bled. What is the brake bracket torque?",
        "I shut it off, locked it and bled the pressure before starting. What is the brake bracket torque?",
    )
    for question in finished:
        assert structural_block(question) is False, question
