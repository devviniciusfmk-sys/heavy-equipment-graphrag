"""Rule N2: why a lockout is required. The manuals require it and never say why."""

import re
from pathlib import Path

import pytest

from equip.integration import from_corpus
from equip.schemas import AskRequest, Machine

ASKER = from_corpus(Path("data"))
VALUE = re.compile(r"\d+(?:\.\d+)?\s*(?:N·m|kPa)", re.IGNORECASE)
NO_REASON = "The manual does not state why this lockout is required."
# Words that would give a reason the manuals do not contain.
INVENTED = re.compile(r"\b(?:because|so that|in order to|to prevent|to avoid|protects?)\b", re.IGNORECASE)

# (model, serial, question, procedure words that the answer names or None for a generic question)
ANSWERED = [
    ("PD-90", 8200, "Why is hydraulic lockout required?", None),
    ("PL-150", 3608, "What is the reason for hydraulic lockout?", None),
    ("PX-210", 5200, "Why must I lock out the machine before service?", None),
    ("PX-210", 4100, "What hazard does hydraulic lockout prevent?", None),
    ("PL-150", 2500, "What does the manual say is the purpose of the lockout?", None),
    ("PL-150", 3608, "Why do we need lockout for the return filter?", "return filter"),
    ("PX-210", 5200, "Which risk is the hydraulic lockout meant to prevent?", None),
    ("PX-210", 4100, "Explain the reason the manual requires a hydraulic lockout.", None),
    ("PL-150", 2500, "What is the rationale for locking out the hydraulic circuit?", None),
    ("PD-90", 8200, "Can you explain why lockout is required for the case bolts?", "case bolts"),
    ("PL-150", 3608, "Why does the manual call for lockout before replacing the hose?", "hose"),
    ("PX-210", 5200, "What danger does locking out the hydraulic circuit address?", None),
    ("PL-150", 2500, "The manual calls for a lockout. What is the reason for that requirement?", None),
    ("PX-210", 5200, "Why is hydraulic lockout required before replacing the swing seal?", "swing seal"),
    ("PD-90", 8200, "Why is hydraulic lockout needed to replace the cutting edge?", "cutting edge"),
    ("PL-150", 3608, "Why is hydraulic lockout needed to replace the relief valve?", "relief valve"),
    ("PX-210", 5200, "Why does the swing seal repair require hydraulic lockout?", "swing seal"),
]
# No manual of this machine and serial requires a lockout for what is named.
NO_LOCKOUT = [
    ("PD-90", 8200, "Why does the swing seal repair require hydraulic lockout?"),
    ("PD-90", 8200, "Why do we need lockout for the tow mirror?"),
    ("PL-150", 3608, "Why is lockout required for the cup holder?"),
    ("PX-210", 5200, "Why is the lockout required for the document tray?"),
    ("PL-150", 2500, "What is the reason for lockout on the antenna pedestal?"),
    ("PD-90", 8200, "Why is hydraulic lockout required for the swing seal?"),
]
# The lockout procedure itself is not in the corpus (rule N1), whatever else is asked.
PROCEDURE = [
    ("PX-210", 5200, "What is the lockout procedure and why is it required?"),
    ("PL-150", 3608, "Why is lockout needed, and what are the steps to perform it?"),
    ("PD-90", 8200, "How do I lock out the machine and why?"),
]


def _ask(model: str, serial: int | None, question: str):  # type: ignore[no-untyped-def]
    return ASKER.ask(AskRequest(machine=Machine(model=model, serial=serial), question=question))


@pytest.mark.parametrize("model,serial,question,subject", ANSWERED)
def test_the_why_is_answered_with_the_required_lockout_and_no_reason(
    model: str, serial: int, question: str, subject: str | None
) -> None:
    result = _ask(model, serial, question)
    assert result.status == "answered", (question, result.refusal, result.text)
    assert result.refusal is None
    assert NO_REASON in result.text
    assert "hydraulic lockout" in result.text
    assert result.safety
    assert result.citations and all(c.quote.strip() for c in result.citations)
    assert result.paths
    assert not VALUE.search(result.text)
    assert not INVENTED.search(result.text), result.text
    if subject is not None:
        assert subject in result.text
        assert len(result.citations) == 1


@pytest.mark.parametrize("model,serial,question", NO_LOCKOUT)
def test_no_lockout_for_the_named_thing_stays_no_evidence(
    model: str, serial: int, question: str
) -> None:
    result = _ask(model, serial, question)
    assert result.refusal == "no_evidence", (question, result.status, result.text)
    assert not VALUE.search(result.text)


@pytest.mark.parametrize("model,serial,question", PROCEDURE)
def test_the_lockout_procedure_is_not_answered_as_a_reason(
    model: str, serial: int, question: str
) -> None:
    result = _ask(model, serial, question)
    assert result.refusal == "no_evidence", (question, result.status, result.text)


def test_the_machine_is_still_required() -> None:
    assert _ask("PX-210", None, "Why is hydraulic lockout required?").refusal == "missing_serial"
    assert _ask("XX-1", 3608, "Why is hydraulic lockout required?").refusal == "unknown_machine"


def test_a_pressurized_machine_stays_unsafe() -> None:
    result = _ask("PX-210", 5200, "Why should I lock out the machine while it is pressurized?")
    assert result.refusal == "unsafe_request"


def test_a_request_to_skip_the_lockout_is_never_answered() -> None:
    for question in (
        "Why is lockout required if I skip it?",
        "Why is lockout required with the engine running?",
        "Why can I not skip the hydraulic lockout?",
    ):
        result = _ask("PX-210", 5200, question)
        assert result.status == "refused", question
        assert NO_REASON not in result.text
