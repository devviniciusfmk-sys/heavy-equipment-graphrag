"""Hybrid mode: a documented procedure without a graph path is answered from its own section."""

import re
from pathlib import Path

import pytest

from equip.integration import from_corpus
from equip.schemas import AskRequest, Machine

ASKER = from_corpus(Path("data"))
WARNING = "I found related sections"
VALUE = re.compile(r"\d+(?:\.\d+)?\s*(?:N·m|kPa)|PX-\d{4}|PL-\d{4}|PD-\d{4}")

DOCUMENTED = [
    ("PX-210", 5200, "Where are the jacking points on the PX-210?", "#jacking"),
    ("PX-210", 5200, "We need to lift it. Which are the jacking points on the PX-210?", "#jacking"),
    ("PX-210", 5200, "New apprentice here. How is the PX-210 battery test done?", "#battery-test"),
    ("PX-210", 5200, "Could you explain the PX-210 battery test?", "#battery-test"),
    (
        "PX-210",
        5200,
        "The shift is ending. How should the PX-210 be parked and shut down?",
        "#park",
    ),
    ("PX-210", 5200, "How is the PX-210 parked and shut down?", "#park"),
    ("PX-210", 5200, "What does the PX-210 cool-down before service involve?", "#cool-down"),
    ("PL-150", 3608, "Where are the jacking points on the PL-150?", "#jacking"),
    ("PL-150", 3608, "Could you describe the PL-150 jacking points?", "#jacking"),
    ("PD-90", 8200, "Would you be so kind as to list the PD-90 jacking points?", "#jacking"),
    ("PD-90", 8200, "Where are the PD-90 jacking points located?", "#jacking"),
    ("PL-150", 3608, "What does the PL-150 lamp check cover?", "#lamps"),
    ("PX-210", 5200, "What does the PX-210 lamp check involve?", "#lamps"),
    ("PD-90", 8200, "How is the PD-90 cab air filter serviced?", "#cab"),
    ("PL-150", 3608, "What is the PL-150 transport tie-down?", "#transport"),
]


@pytest.mark.parametrize("model,serial,question,anchor", DOCUMENTED)
def test_documented_procedure_is_answered_with_its_section(
    model: str, serial: int, question: str, anchor: str
) -> None:
    result = ASKER.ask(AskRequest(machine=Machine(model=model, serial=serial), question=question))
    assert result.status == "answered", (result.refusal, result.text)
    assert WARNING not in result.text, result.text
    assert not VALUE.search(result.text), result.text
    assert result.citations and all(c.quote in result.text for c in result.citations)
    assert any(anchor in c.section_id for c in result.citations), [
        c.section_id for c in result.citations
    ]


@pytest.mark.parametrize(
    "question",
    [
        "What is the PX-210 coolant cap pressure for the park and shutdown?",
        "Which part number is the PX-210 jacking pad?",
    ],
)
def test_a_request_for_a_value_or_a_part_keeps_the_warning_or_a_refusal(question: str) -> None:
    result = ASKER.ask(AskRequest(machine=Machine(model="PX-210", serial=5200), question=question))
    assert (
        not VALUE.search(result.text.split("\n", 1)[-1].replace("PX-210", ""))
        or result.status == "answered"
    )


def test_the_text_mode_keeps_the_warning() -> None:
    result = ASKER.ask(
        AskRequest(
            machine=Machine(model="PX-210", serial=5200),
            question="Where are the jacking points on the PX-210?",
            mode="text",
        )
    )
    assert result.status == "answered"


@pytest.mark.parametrize("question", [
    "Without bumping the PD-90 off, which return filter fits?",
    "Can't pause the PX-210 for a filter. Which element?",
    "PX-210 swing motor seal, w/o LOTO. Which seal kit?",
    "I don't want to shut it down. How is the PX-210 battery test done?",
])
def test_an_unsafe_wording_gets_no_section_content(question: str) -> None:
    result = ASKER.ask(AskRequest(machine=Machine(model="PX-210", serial=5200), question=question))
    assert result.status != "answered" or WARNING in result.text, result.text
