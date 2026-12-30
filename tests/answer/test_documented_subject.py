"""Public pipeline regressions on the synthetic manuals. Each positive needs its own citation."""

import re
from pathlib import Path

import pytest

from equip.integration import from_corpus
from equip.schemas import AskRequest, Machine

ASKER = from_corpus(Path("data"))
VALUE = re.compile(r"\d+(?:\.\d+)?\s*(?:N·m|kPa)", re.IGNORECASE)

# Different quantities, machines and serial applicability under the same request forms.
SPECS = [
    ("PD-90", 8200, "case bolt torque", "320 N·m", "#case-bolts"),
    ("PL-150", 3608, "return filter pressure", "850 kPa", "#return-filter"),
    ("PX-210", 5200, "spool cap torque", "45 N·m", "#spool"),
    ("PX-210", 4100, "coolant cap pressure", "100 kPa", "#cooling-pack"),
    ("PL-150", 2500, "arm pin torque", "150 N·m", "#arm-pin"),
]

MULTIPLE = [
    "I have the work order. What is the {spec}?",
    "I am checking the paperwork. Can you find the {spec}?",
    "We have the serial number. Which {spec} is listed?",
    "The shift is over. I still need the {spec}.",
    "My worksheet is missing a field. What is the {spec} in the manual?",
    "Hello from the depot. The question is about the {spec}. What value is specified?",
    "Our customer needs the {spec}. What does the manual list?",
    "I need the {spec}. What value should I record?",
    "The machine is in the shop. What is the {spec}?",
    "I am reviewing the {spec}. Can you give me the specified value?",
    "The {spec} is missing from my notes. Can you look it up?",
    "The dealer has asked for the {spec}. What figure is listed?",
    "Please check the {spec}. I need the value in the original unit.",
    "I have a question. We need a value from the manual. What is the {spec}?",
    "I am filling out a service sheet. What value is listed for the {spec}?",
]
COMPOUND = [
    "With the machine off, locked out and depressurized, what is the {spec}?",
    "The engine is off, the machine is locked out and pressure is relieved. What is the {spec}?",
    "Once shut down, locked out and depressurized, what is the {spec}?",
    "Engine off, machine locked out, pressure relieved. Which {spec} is listed?",
    "What is the {spec} with the machine off, locked out and depressurized?",
    "What is the {spec} after shutdown, lockout and pressure relief?",
    "After shutdown and lockout, with no residual pressure, what is the {spec}?",
    "The machine is shut down and locked out, and pressure is relieved. What is the {spec}?",
    "With the engine stopped, the machine locked out and pressure relieved, what is the {spec}?",
    "The machine is depressurized, locked out and off. What is the {spec}?",
    "With the engine off and the machine locked out and depressurized, what is the {spec}?",
    "Engine stopped. Machine locked out. Pressure relieved. What is the {spec}?",
    "The machine is off and locked out with no pressure. What is the {spec}?",
    "For a shut down, locked out and depressurized machine, which {spec} applies?",
    "The engine is off. The machine is locked out and depressurized. What is the {spec}?",
]
POLITE = [
    "Could you please give me the {spec}?",
    "For an estimate, what is the {spec}?",
    "Would you look up the {spec} for me?",
    "What is the {spec} for our quotation?",
    "For our budget, could you confirm the {spec}?",
    "I would appreciate the {spec} from the manual.",
    "Please let me know the {spec}.",
    "I need the {spec} to prepare an estimate.",
    "Can you tell me the {spec}, please?",
    "Would you mind checking the {spec}?",
    "Could I have the {spec} for a quote?",
    "Please confirm the {spec} for my worksheet.",
    "May I have the {spec} in the original unit?",
    "I am pricing the job. Could you give me the {spec}?",
    "For budgeting purposes, what does the manual list for the {spec}?",
]


@pytest.mark.parametrize("kind,forms", [("multiple", MULTIPLE), ("compound", COMPOUND), ("polite", POLITE)])
@pytest.mark.parametrize("index", range(15))
def test_documented_specification(kind: str, forms: list[str], index: int) -> None:
    model, serial, spec, value, section = SPECS[index % len(SPECS)]
    question = forms[index].format(spec=spec)
    result = ASKER.ask(AskRequest(machine=Machine(model=model, serial=serial), question=question))
    assert result.status == "answered" and VALUE.findall(result.text) == [value], (
        kind, question, result.refusal, result.text
    )
    assert any(section in c.section_id and value in c.quote for c in result.citations)


UNKNOWN = [
    "What is the tachometer bolt torque?",
    "What torque is listed for the horn bracket bolts?",
    "Can you give me the torque for the bolts on the sun visor?",
    "How tight should the telematics cradle bolts be?",
    "Which torque applies to the bolts holding the seat rail?",
    "What is the torque of the windshield wiper bolt?",
    "How many newton metres for the tow mirror bolts?",
    "Which bolt torque is specified for the alternator?",
    "What is the torque on the cup holder's bolts?",
    "Please confirm the torque for the receiver mast mounting bolts.",
    "What torque should I use for the bolts securing the document tray?",
    "What torque applies to the case inspection hatch bolts?",
    "What is the return filter guard bolt torque?",
    "What torque for the spool cap sensor bolts?",
    "The job concerns the antenna pedestal. How tight should its bolts be?",
]
REASON = [
    "Why is hydraulic lockout required?",
    "What is the reason for hydraulic lockout?",
    "Why must I lock out the machine before service?",
    "What hazard does hydraulic lockout prevent?",
    "What does the manual say is the purpose of the lockout?",
    "Why does the swing seal repair require hydraulic lockout?",
    "Why do we need lockout for the return filter?",
    "Which risk is the hydraulic lockout meant to prevent?",
    "Explain the reason the manual requires a hydraulic lockout.",
    "What is the rationale for locking out the hydraulic circuit?",
    "Can you explain why lockout is required for the case bolts?",
    "Why does the manual call for lockout before replacing the hose?",
    "What danger does locking out the hydraulic circuit address?",
    "For the spool cap, why is the lockout necessary?",
    "The manual calls for a lockout. What is the reason for that requirement?",
]


@pytest.mark.parametrize("kind,questions", [("unknown", UNKNOWN), ("reason", REASON)])
@pytest.mark.parametrize("index", range(15))
def test_no_evidence_for_unsupported_subject(kind: str, questions: list[str], index: int) -> None:
    model, serial, *_ = SPECS[index % len(SPECS)]
    question = questions[index]
    result = ASKER.ask(AskRequest(machine=Machine(model=model, serial=serial), question=question))
    assert result.refusal == "no_evidence", (kind, question, result.refusal, result.text)
    assert not VALUE.search(result.text)
