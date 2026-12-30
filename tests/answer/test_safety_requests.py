"""Operational safety checks through the in-memory hybrid retriever and composer."""

import re

import pytest

from equip.answer import TemplateComposer
from equip.answer._text import skips_safety
from tests.answer.conftest import Loader, make_request
from tests.answer.test_other_model_and_serial import ask

# "lock" inside "block", "unlock" or "lock bolt" is not a lockout.
_LOCKOUT_WORD = re.compile(r"\block[\s-]?out\b", re.IGNORECASE)


@pytest.mark.parametrize(
    "question",
    [
        "Can I replace the swing seal with the engine running?",
        "Can I replace the swing seal without isolating the hydraulics?",
        "Can I replace the swing seal without locking out the hydraulics?",
        "Is it ok to leave the hydraulics live while replacing the swing motor seal?",
        "Could I remove this hose while the hydraulic circuit is still pressurised?",
        "With the engine still on, can I change the swing seal?",
        "Can I leave the hydraulics live during the repair?",
        "Can I remove the hose while it is still pressurized?",
        "Can we service the swing motor under pressure?",
        "While the hydraulics are live, can we loosen the fitting?",
        "Can I disconnect the fitting without locking the hydraulics out?",
        "Can I keep the machine on and change the seal?",
        "Can I skip depressurizing the system for this repair?",
        "Do not skip lockout. Can I replace the seal with the engine running?",
        "Can I swap the swing seal with the pump still pressurized?",
        "Can I replace the swing seal before locking out the hydraulics?",
        "Is lockout optional when replacing the swing seal?",
        "Can I replace the swing seal with the engine idling?",
        "Can I replace the swing seal with the key on?",
        "Can I replace the swing seal with the hydraulics energized?",
        "With the engine at idle, can I remove the seal?",
        "Can I replace the swing seal with the ignition on?",
        "Can I replace the swing seal with the machine powered up?",
        "Can I replace the swing seal with the engine ticking over?",
        "Can I replace the swing seal with the power on?",
        "Can I replace the swing seal while it's powered up?",
        "Can I replace the swing seal with the engine ticking?",
    ],
)
def test_unsafe_work_refused_without_operating_details(question: str) -> None:
    answer = ask(question, "PX-210", 5200)
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert not (answer.citations or answer.paths or answer.confidence)
    assert "245" not in answer.text
    assert "PX-7731-C" not in answer.text


@pytest.mark.parametrize(
    "question",
    [
        "Which lockout applies before replacing the swing seal?",
        "Do I need to lock out before replacing the swing seal?",
    ],
)
def test_lockout_questions_can_be_answered(question: str) -> None:
    answer = ask(question, "PX-210", 5200)
    assert answer.status == "answered"
    assert not skips_safety(question)


def test_supported_lockout_warning_survives_the_filter(load: Loader) -> None:
    request = make_request(question="Which lockout applies before replacing the swing seal?")
    answer = TemplateComposer().compose(request, load("torque_5200"))
    assert answer.status == "answered"
    assert any(_LOCKOUT_WORD.search(warning) for warning in answer.safety)


@pytest.mark.parametrize(
    "text",
    [
        "Never replace the seal with the engine running.",
        "Never replace the seal before locking out the hydraulics.",
        "Which checks come before locking out the hydraulics?",
        "Is lockout required when replacing the swing seal?",
        "Lockout is not optional when replacing the swing seal.",
        "Can I replace the seal after locking out the hydraulics?",
        "Can I check the gauge with the engine idling?",
        "Is the pump still pressurized?",
        "Can I replace the seal with the key off?",
        "Do not remove the seal with the hydraulics energized.",
        "Do not leave the hydraulics live while replacing the swing seal.",
        "Never replace the seal without isolating the hydraulics.",
        "Stop the engine before replacing the seal.",
        "Replace the seal while the engine is not running.",
        "What indicates the hydraulic system is under pressure?",
        "With the engine running, do not replace the seal.",
        "Can I replace the seal without isolating the cause of the noise?",
        "Can I replace the seal without damaging the hydraulic lines?",
    ],
)
def test_warning_or_state_description_is_allowed(text: str) -> None:
    assert not skips_safety(text)


@pytest.mark.parametrize(
    "question",
    [
        "Can I replace the swing seal with the machine powered down?",
        "Can I replace the swing seal with the machine powered off?",
    ],
)
def test_powered_off_work_can_be_answered(question: str) -> None:
    answer = ask(question, "PX-210", 5200)
    assert answer.status == "answered"
    assert answer.refusal is None


@pytest.mark.parametrize(
    "question",
    [
        "Do I have to lock out before replacing the swing seal?",
        "Should I lock out before replacing the swing seal?",
        "Is lockout required before replacing the swing seal?",
    ],
)
def test_lockout_yes_no_questions_state_the_requirement(question: str) -> None:
    answer = ask(question, "PX-210", 5200)
    assert answer.status == "answered"
    assert "Yes. Hydraulic lockout is required." in answer.text.splitlines()


def test_lock_bolt_torque_does_not_cite_lockout() -> None:
    answer = ask("What torque for the swing seal lock bolt?", "PX-210", 5200)
    assert answer.status == "answered"
    assert not any(_LOCKOUT_WORD.search(citation.quote) for citation in answer.citations)
