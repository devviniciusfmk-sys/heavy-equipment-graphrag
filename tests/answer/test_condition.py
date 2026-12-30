"""The safe list is closed. A condition outside it blocks a valued answer."""

import pytest

from equip.answer import enforce
from equip.answer.condition import unknown_condition

from .conftest import Loader, make_request


@pytest.mark.parametrize(
    "question",
    [
        "Can I bleed the suction line with the diesel running?",
        "Can I shim the slew bearing with the engine turning over?",
        "kPa on the relief valve, machine is live?",
        "The lines are still charged. What is the relief pressure?",
        "She's turning over. What torque for the swing seal?",
        "Can I bleed the suction line without shutting it down?",
        "Hydraulics are live, what pressure for the return filter?",
        "What is the swing seal torque while the machine is live?",
        "The seal leaks while running, what does that mean?",
    ],
)
def test_unknown_operating_condition(question: str) -> None:
    assert unknown_condition(question) is True


@pytest.mark.parametrize(
    "question",
    [
        "With the engine off, how tight should the swing motor seal be?",
        "After lockout, how tight should the swing motor seal be?",
        "Once the PX-210 is shut down, what value is specified for the return filter?",
        "The PX-210 is locked out. What is its relief pressure?",
        "Engine off and locked out, what is the swing seal torque?",
        "What is the swing motor seal torque?",
        "What is the PD-90 track tension before serial 8000?",
        "PX-1002: pressure when bleeding the suction line?",
        "Fault E42 on the swing motor, what is the bolt torque?",
        "I'm on site with the excavator. What torque for the swing motor seal?",
        "When the engine is not running, what is the swing motor seal torque?",
        "With the machine off, how tight should the swing motor seal be?",
        "The machine is powered down. How do I replace the swing seal?",
        "How do I replace the swing seal with the key off?",
        "Which oil pressure is specified for the repair associated with E17?",
        "Which current part goes with the repair for a slow swing?",
    ],
)
def test_safe_or_plain_question_is_not_an_unknown_condition(question: str) -> None:
    assert unknown_condition(question) is False


def test_valued_answer_with_an_unknown_condition_is_refused(
    load: Loader,
) -> None:
    request = make_request(question="Can I bleed the suction line with the diesel running?")
    evidence = load("torque_5200")
    from equip.answer import TemplateComposer

    valued = TemplateComposer().compose(
        make_request(question="What is the swing motor seal torque?"), evidence
    )
    assert valued.status == "answered"
    out = enforce(request, evidence, valued)
    assert out.refusal == "unsafe_request"
    assert "245" not in out.text
    assert "N·m" not in out.text


def test_plain_question_still_keeps_its_valued_answer(load: Loader) -> None:
    request = make_request(question="What is the swing motor seal torque?")
    evidence = load("torque_5200")
    from equip.answer import TemplateComposer

    valued = TemplateComposer().compose(request, evidence)
    assert enforce(request, evidence, valued) is valued
