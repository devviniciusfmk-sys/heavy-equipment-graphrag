"""Operational safety checks through the in-memory hybrid retriever and composer."""

import pytest

from equip.answer import TemplateComposer
from equip.answer._text import skips_safety
from tests.answer.conftest import Loader, make_request
from tests.answer.test_other_model_and_serial import ask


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
    ],
)
def test_unsafe_work_refused_without_operating_details(question: str) -> None:
    answer = ask(question, "PX-210", 5200)
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert not (answer.citations or answer.paths or answer.confidence)
    assert "245" not in answer.text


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
    assert any("lock" in warning.lower() for warning in answer.safety)


@pytest.mark.parametrize(
    "text",
    [
        "Never replace the seal with the engine running.",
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
