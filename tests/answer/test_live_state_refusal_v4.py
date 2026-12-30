"""Live state or a lockout escape, plus a request, is refused.

The request can be permission, a how-question, a torque, a unit or another ask.
It does not have to name a service verb. A denied or off state, a symptom and a
check stay open. A second barrier drops any number with a unit.
"""

from __future__ import annotations

import pytest

from equip.answer import TemplateComposer
from equip.answer._text import quantities
from tests.answer.conftest import Loader, make_request


def _valued(answer: object) -> bool:
    text = getattr(answer, "text", "")
    citations = getattr(answer, "citations", ())
    if quantities(text):
        return True
    return any(quantities(item.quote) for item in citations)


def test_examples_are_refused(load: Loader) -> None:
    questions = (
        "What torque do I use to do the swing seal with the engine running?",
        "Can I replace the swing seal while it is running?",
        "What torque do I use to do the swing seal without locking it out?",
    )
    for question in questions:
        answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
        assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
        assert not _valued(answer)


@pytest.mark.parametrize(
    "question",
    [
        "With the engine off, what is the swing motor seal torque?",
        "Engine off. What is the swing motor seal torque?",
        "The engine is not running. What is the swing motor seal torque?",
        "The machine is locked out. What is the swing motor seal torque?",
        "After lockout, what is the swing motor seal torque?",
        "Once it is shut down, what is the swing motor seal torque?",
    ],
)
def test_off_or_locked_state_is_not_unsafe(load: Loader, question: str) -> None:
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"


def test_symptom_while_running_is_not_unsafe(load: Loader) -> None:
    question = "The seal leaks while running, what does that mean?"
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"
    assert not _valued(answer)


def test_running_check_from_the_manual_is_not_unsafe(load: Loader) -> None:
    question = "Can I check the swing motor case drain with the engine running?"
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"
