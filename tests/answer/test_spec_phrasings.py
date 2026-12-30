"""Specification lookups retain the cited component across ordinary workshop phrasing."""

from pathlib import Path

import pytest

from equip.integration import from_corpus
from equip.schemas import AskRequest, Machine


@pytest.mark.parametrize(
    ("question", "model", "serial", "value", "section"),
    [
        ("The cap on the spool is tightened to how many N·m?", "PX-210", 5200, "45 N·m", "#spool"),
        (
            "How many kPa does the manual give for the filter in the return circuit?",
            "PX-210",
            4100,
            "900 kPa",
            "#return-filter",
        ),
        ("Which torque is listed for the fuel injectors?", "PX-210", 4200, "28 N·m", "#injector"),
        (
            "What should the pin on the lift arm be torqued to?",
            "PL-150",
            3510,
            "175 N·m",
            "#arm-pin",
        ),
        ("Return fliter pressure in kPa?", "PL-150", 3608, "850 kPa", "#return-filter"),
        ("Cap for the coolant system: how many kPa?", "PX-210", 5900, "100 kPa", "#cooling-pack"),
        (
            "Could you look up the pressure listed for tensioning the tracks?",
            "PD-90",
            6250,
            "2800 kPa",
            "#track",
        ),
    ],
)
def test_cited_specification(
    question: str, model: str, serial: int, value: str, section: str
) -> None:
    asker = from_corpus(Path("data"))
    request = AskRequest(question=question, machine=Machine(model=model, serial=serial))
    answer = asker.ask(request)
    if answer.refusal == "needs_lockout_confirmation":
        answer = asker.ask(request.model_copy(update={"lockout_confirmed": True}))
    assert answer.status == "answered"
    assert value in answer.text
    assert any(c.section_id.split("#")[-1].startswith(section[1:]) for c in answer.citations)
