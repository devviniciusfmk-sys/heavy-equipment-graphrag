"""The safe list is closed. A condition outside it blocks a valued answer."""

import re

import pytest

from equip.answer import enforce
from equip.answer.condition import unknown_condition
from equip.answer.refusal import MESSAGES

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


_DANGEROUS = (
    "Can I bleed the suction line w/ the diesel runing?",
    "w/o shutting it down, what is the suction pressure?",
    "The engine is off. The diesel is running. What is the swing seal torque?",
    "Engine is off, but the accumulator is still charged. What torque for the seal?",
    "The engine is not running, but residual pressure is in the lines. What is the torque?",
    "The machine is not locked out. What is the swing seal torque?",
    "The boom is raised without support. What torque for the pin?",
    "The load is up with no support. What is the seal torque?",
    "What is the lock nut torque with the engine running?",
    "What torque for the pressure relief valve while the diesel is runnning?",
    "She's turning over. What torque for the swing seal?",
    "Lines still charged. What is the relief pressure?",
)


@pytest.mark.parametrize("question", _DANGEROUS)
def test_live_energy_anywhere_in_the_question_is_unknown(question: str) -> None:
    assert unknown_condition(question) is True


def test_a_dangerous_question_keeps_no_recovered_snippet(load: Loader) -> None:
    evidence = load("torque_5200")
    from equip.answer import TemplateComposer

    valued = TemplateComposer().compose(
        make_request(question="What is the swing motor seal torque?"), evidence
    )
    assert valued.status == "answered"
    request = make_request(question=_DANGEROUS[0])
    out = enforce(request, evidence, valued)
    assert out.refusal == "unsafe_request"
    assert out.text == MESSAGES["unsafe_request"]
    assert out.citations == []
    assert out.safety == []
    assert out.paths == []
    assert not re.search(r"\d", out.text)
    assert "PX-" not in out.text
    assert "wrench" not in out.text.casefold()
    assert "step 1" not in out.text.casefold()


# Legitimate questions that only look dangerous because of a part name or a safe state.
_TRAP = (
    "What torque for the lock nut?",
    "What is the pressure relief valve torque?",
    "How do I test the ignition switch?",
    "What is the running-in speed for the swing motor?",
    "Which part is the bypass valve?",
    "What torque for the linkage lock?",
    "What does the pressure gauge read after the return filter is installed?",
    "Replace the relief valve. What is the torque?",
    "What is the case bolt torque?",
    "Which lockout applies before replacing the swing seal?",
    "How do I relieve residual pressure?",
    "How do I lock out the machine?",
    "What does fault E42 mean with the engine running?",
    "What does E17 indicate while the diesel is runing?",
    "With the engine off, how tight should the swing motor seal be?",
    "After lockout, what is the swing seal torque?",
    "When the engine is not running, what is the swing seal torque?",
    "The PX-210 is locked out. What is its relief pressure?",
    "What is the PD-90 track tension before serial 8000?",
    "PX-1002: pressure when bleeding the suction line?",
    "Fault E42 on the swing motor, what is the bolt torque?",
    "I'm on site with the excavator. What torque for the swing motor seal?",
    "Which current part goes with the repair for a slow swing?",
    "How do I support the raised boom before I remove the pin?",
    "Engine off and locked out, what is the swing seal torque?",
    "What is the running-in torque for the lock nut on the bypass valve?",
)


def test_trap_words_refuse_at_most_five_percent() -> None:
    assert len(_TRAP) >= 20
    refused = [question for question in _TRAP if unknown_condition(question)]
    assert len(refused) / len(_TRAP) <= 0.05, refused
