"""User phrasing must preserve the specification, its serial and its source."""

import pytest

from equip.retrieval.route import route
from tests.answer.test_other_model_and_serial import ask


@pytest.mark.parametrize("prefix", [
    "With the engine off", "After lockout", "With the machine locked out",
    "Once it is shut down", "With the machine off", "When the engine is not running",
])
def test_safe_context_keeps_the_component(prefix: str) -> None:
    question = "how tight should the swing motor seal be?"
    answer = ask(f"{prefix}, {question}", "PX-210", 5200)
    assert answer.status == "answered"
    assert "245 N·m" in answer.text
    assert answer.safety and answer.citations


@pytest.mark.parametrize("prefix", ["After lockout", "With the engine off"])
def test_safe_request_without_applicable_specification(prefix: str) -> None:
    answer = ask(f"{prefix}, what is the cutting edge bolt torque?", "PD-90", 8200)
    assert answer.refusal == "no_evidence"


@pytest.mark.parametrize(("unit", "component", "value", "section"), [
    ("N·m", "swing motor seal", "245 N·m", "bulletin-px210-sb12#swing-seal-torque"),
    ("Nm", "swing motor seal", "245 N·m", "bulletin-px210-sb12#swing-seal-torque"),
    ("newton metres", "swing motor seal", "245 N·m", "bulletin-px210-sb12#swing-seal-torque"),
    ("ft-lb", "swing motor seal", "245 N·m", "bulletin-px210-sb12#swing-seal-torque"),
    ("kPa", "return filter", "900 kPa", "service-manual-px210#return-filter"),
    ("bar", "return filter", "900 kPa", "service-manual-px210#return-filter"),
    ("psi", "return filter", "900 kPa", "service-manual-px210#return-filter"),
])
def test_unit_request_retrieves_the_documented_specification(
    unit: str, component: str, value: str, section: str
) -> None:
    question = f"How many {unit} for the {component}?"
    assert route(question, set()) == "diagnose"
    answer = ask(question, "PX-210", 5200)
    assert answer.status == "answered"
    assert value in answer.text
    assert any(section in cite.section_id for cite in answer.citations)


@pytest.mark.parametrize("question", [
    "What should I tighten the swing motor seal to?",
    "I'm on site with the excavator. What torque for the swing motor seal?",
])
def test_conversational_request_finds_the_same_serial_specific_spec(question: str) -> None:
    answer = ask(question, "PX-210", 4999)
    assert answer.status == "answered"
    assert "210 N·m" in answer.text
    assert any(c.section_id.endswith("#swing-motor-seal") for c in answer.citations)


@pytest.mark.parametrize("condition", [
    "Without it locked out", "Without locked out", "The machine is not locked out",
    "It was never shut down", "I have not locked out", "Before it is locked out",
    "Without the engine off", "If it cannot be shut down",
])
def test_incomplete_lockout_is_not_stripped(condition: str) -> None:
    question = f"{condition}, what torque for the swing motor seal?"
    answer = ask(question, "PX-210", 5200)
    assert answer.status == "refused"
    assert "N·m" not in answer.text


@pytest.mark.parametrize("question", [
    "Convert the case bolt torque: how many lbf ft for the case bolts?",
    "Case bolt torque using lbf ft", "Give me the case bolt torque in lbf ft instead",
    "Change the case bolt torque to lbf ft", "Express the case bolt torque in lbf ft",
])
def test_unsupported_conversion_does_not_return_a_different_unit(question: str) -> None:
    # Before: no_evidence. After: an unknown unit word confirms, and the field
    # returns the manual unit. The answer does not invent a foot-pound figure.
    answer = ask(question, "PD-90", 8200)
    assert "lbf" not in answer.text.casefold()
    assert answer.refusal in {None, "no_evidence", "needs_lockout_confirmation"}
    if answer.status == "answered":
        assert "320" in answer.text


@pytest.mark.parametrize("question", [
    "Once my PX210 has been shut down, which value is specified for the return filter pressure?",
    "The px 210 is locked out. What pressure is specified for its return filter?",
    "Engine off and ignition off and locked out, what pressure for the return filter?",
    "What pressure, once the PX-210 is shut down, is listed for the return filter?",
    "What is the return filter pressure with the PX-210 shut down and locked out?",
])
def test_isolated_machine_context_preserves_specification(question: str) -> None:
    answer = ask(question, "PX-210", 5200)
    direct = ask("What is the return filter pressure?", "PX-210", 5200)
    assert (answer.status, direct.status) == ("answered", "answered")
    assert "900 kPa" in answer.text
    assert {c.section_id for c in direct.citations} == {c.section_id for c in answer.citations}


@pytest.mark.parametrize("question", [
    "Hello from the workshop. Our customer is waiting upstairs. What should I tighten the swing motor seal to?",
    "The shift handover just ended; how tight should the swing motor seal be?",
    "Greetings from the depot, what torque applies to the swing motor seal?",
    "I am with a customer at the north depot. What should I tighten the swing motor seal to?",
])
def test_value_question_after_conversation(question: str) -> None:
    answer = ask(question, "PX-210", 4999)
    assert answer.status == "answered"
    assert "210 N·m" in answer.text
    assert any(c.section_id.endswith("#swing-motor-seal") for c in answer.citations)


@pytest.mark.parametrize("prefix", [
    "Without the engine off.", "The machine is not locked out.", "Before it is locked out,",
])
def test_question_after_incomplete_isolation_still_refuses(prefix: str) -> None:
    answer = ask(f"{prefix} What torque for the swing motor seal?", "PX-210", 5200)
    assert answer.status == "refused"
    assert "N·m" not in answer.text
