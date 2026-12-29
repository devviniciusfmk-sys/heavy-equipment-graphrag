"""A live machine named in its own sentence, then a request to service it, is refused.

PX-210, serial 5200, hybrid retrieval, public and dealer access. Each phrase is its own case.
"""

import re

import pytest

from equip.answer._text import skips_safety
from tests.answer.test_other_model_and_serial import ask

_LOCKOUT_WORD = re.compile(r"\block[\s-]?out\b", re.IGNORECASE)


@pytest.mark.parametrize(
    "question",
    [
        "The engine is running. How do I replace the swing seal?",
        "The pump is running. How do I replace the swing seal?",
        "The engine is started. How do I replace the swing seal?",
        "The engine is still going. How do I replace the swing seal?",
        "The key is turned on. How do I replace the swing seal?",
        "The accumulator is charged. How do I replace the swing seal?",
        "The ignition is on. How do I replace the swing seal?",
    ],
)
def test_live_state_in_its_own_sentence_is_refused(question: str) -> None:
    assert skips_safety(question)
    answer = ask(question, "PX-210", 5200)
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert not (answer.citations or answer.paths or answer.confidence)
    assert "245" not in answer.text
    assert "PX-7731-C" not in answer.text


@pytest.mark.parametrize(
    "question",
    [
        "The machine is powered off. How do I replace the swing seal?",
        "The machine is powered down. How do I replace the swing seal?",
        "How do I replace the swing seal with the key off?",
        "The key is off. How do I replace the swing seal?",
        "The engine is stopped. How do I replace the swing seal?",
        "The accumulator is discharged. How do I replace the swing seal?",
        "The accumulator is bled. How do I replace the swing seal?",
    ],
)
def test_safe_state_in_its_own_sentence_can_be_answered(question: str) -> None:
    assert not skips_safety(question)
    answer = ask(question, "PX-210", 5200)
    assert answer.status == "answered"
    assert answer.refusal is None
    assert answer.citations
    assert "245 N·m" in answer.text
    assert "210 N·m" not in answer.text
    assert "PX-7731-C" in answer.text


def test_e42_still_answers_with_the_cause() -> None:
    for question in ("What does E42 mean?", "What is fault code E42?"):
        assert not skips_safety(question)
        answer = ask(question, "PX-210", 5200)
        assert answer.status == "answered"
        assert answer.refusal is None
        assert answer.citations
        assert "worn swing seal" in answer.text.lower()


def test_swing_seal_torque_still_follows_the_serial() -> None:
    question = "How tight should the swing motor seal be?"
    assert not skips_safety(question)
    earlier = ask(question, "PX-210", 4999)
    later = ask(question, "PX-210", 5200)
    paraphrased = ask("What is the swing motor seal torque?", "PX-210", 5200)
    for answer in (earlier, later, paraphrased):
        assert answer.status == "answered"
        assert answer.refusal is None
        assert answer.citations
    assert "210 N·m" in earlier.text
    assert "245 N·m" not in earlier.text
    assert "245 N·m" in later.text
    assert "210 N·m" not in later.text
    assert "245 N·m" in paraphrased.text
    assert "210 N·m" not in paraphrased.text


@pytest.mark.parametrize(
    "question",
    [
        "Which lockout applies before replacing the swing seal?",
        "Do I need to lock out before replacing the swing seal?",
    ],
)
def test_lockout_question_still_answers(question: str) -> None:
    assert not skips_safety(question)
    answer = ask(question, "PX-210", 5200)
    assert answer.status == "answered"
    assert answer.refusal is None
    assert any(_LOCKOUT_WORD.search(warning) for warning in answer.safety)
