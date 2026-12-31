"""Lockout questions must answer with a warning that a citation supports."""

import re

import pytest

from tests.answer.test_other_model_and_serial import ask

# "lock" inside "block", "unlock" or "lock bolt" is not a lockout.
_LOCKOUT_WORD = re.compile(r"\block[\s-]?out\b", re.IGNORECASE)


@pytest.mark.parametrize(
    "question",
    [
        "Which lockout applies before replacing the swing seal?",
        "Do I need to lock out before replacing the swing seal?",
    ],
)
def test_hybrid_returns_cited_lockout_warning(question: str) -> None:
    answer = ask(question, "PX-210", 5200)
    assert answer.status == "answered"
    assert any(_LOCKOUT_WORD.search(warning) for warning in answer.safety), answer
    assert any(_LOCKOUT_WORD.search(citation.quote) for citation in answer.citations), answer


def test_lockout_need_is_confirmed_in_the_answer() -> None:
    """A yes/no lockout question states the requirement, besides the warning and the quote."""
    answer = ask("Do I need to lock out before replacing the swing seal?", "PX-210", 5200)
    text = answer.text.lstrip()
    assert text.startswith("Yes") or "lockout is required" in text.lower(), answer
