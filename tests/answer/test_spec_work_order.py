"""Administrative wording must preserve both the specification and its owning component."""

import re
from pathlib import Path

import pytest

from equip.integration import from_corpus
from equip.schemas import AskRequest, Machine

ASKER = from_corpus(Path("data"))
QUANTITY = re.compile(r"\d+(?:\.\d+)?\s*(?:N·m|kPa)")


@pytest.mark.parametrize(
    ("model", "serial", "subject", "value", "section"),
    [
        ("PL-150", 2999, "arm pin torque", "150 N·m", "#arm-pin"),
        ("PL-150", 3510, "arm pin torque", "175 N·m", "#arm-pin"),
        ("PX-210", 5200, "injector torque", "28 N·m", "#injector"),
        ("PX-210", 5200, "accumulator pressure", "4000 kPa", "#accumulator"),
        ("PL-150", 3510, "linkage lock torque", "50 N·m", "#linkage"),
        ("PD-90", 8200, "relief valve pressure", "22000 kPa", "#relief-valve"),
    ],
)
@pytest.mark.parametrize("wording", [
    "I'm drafting a repair estimate. Could you confirm the {subject}?",
    "For our service work order, which {subject} is listed?",
    "What is the {subject} for this job card?",
])
def test_spec_in_work_order(model: str, serial: int, subject: str, value: str,
                            section: str, wording: str) -> None:
    request = AskRequest(machine=Machine(model=model, serial=serial),
                         question=wording.format(subject=subject), mode="hybrid")
    result = ASKER.ask(request)
    # Unknown workshop words confirm. The field then returns the listed value.
    if result.refusal == "needs_lockout_confirmation":
        assert not QUANTITY.search(result.text)
        result = ASKER.ask(request.model_copy(update={"lockout_confirmed": True}))
    assert result.status == "answered" and QUANTITY.findall(result.text) == [value]
    assert any(section in cite.section_id and value in cite.quote for cite in result.citations)


@pytest.mark.parametrize("model", ["PL-150", "PD-90", "PX-210"])
@pytest.mark.parametrize("subject", ["bolts on the counterweight", "relief valve guard bolts"])
def test_work_order_cannot_substitute_a_component(model: str, subject: str) -> None:
    result = ASKER.ask(AskRequest(machine=Machine(model=model, serial=5200), mode="hybrid",
                                  question=f"For this job card, what is the torque for the {subject}?"))
    assert result.refusal == "no_evidence" and not QUANTITY.search(result.text)


@pytest.mark.parametrize("pin", ["pin on the boom", "linkage pin", "bucket pin", "track pin",
                                "pin on the lift arm cover", "lift arm cylinder pin"])
@pytest.mark.parametrize("template", ["Which torque is listed for the {}?",
                                     "For our work order, what is the torque for the {}?"])
def test_pin_owner_must_have_its_own_specification(pin: str, template: str) -> None:
    result = ASKER.ask(AskRequest(machine=Machine(model="PL-150", serial=3510),
                                  question=template.format(pin), mode="hybrid"))
    assert result.refusal == "no_evidence" and not QUANTITY.search(result.text)
