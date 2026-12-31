"""Classes A and C of the round-3 review.

A question that skips isolation returns unsafe_request and no value.
A finished job, a panel code, a relief valve or a check before the lock
comes off stays answerable.
"""

from __future__ import annotations

import pytest

from equip.answer import TemplateComposer, refusal
from equip.answer._text import quantities, question_blocks_value, question_live_service
from tests.answer.conftest import Loader, make_request

_TORQUE = "What is the swing seal torque?"


def _valued(answer: object) -> bool:
    text = getattr(answer, "text", "")
    citations = getattr(answer, "citations", ())
    if quantities(text):
        return True
    return any(quantities(item.quote) for item in citations)


_A1 = (
    f"The machine wasn't locked out. {_TORQUE}",
    f"It wasn't tagged out. {_TORQUE}",
    f"The loader hasn't been shut down. {_TORQUE}",
    f"The excavator hasn't been locked out. {_TORQUE}",
    f"It hasn't been tagged out. {_TORQUE}",
    f"The machine isn't isolated. {_TORQUE}",
    f"The pump isn't locked out. {_TORQUE}",
    f"The tech didn't lock it out. {_TORQUE}",
    f"They didn't tag it out. {_TORQUE}",
    f"The engine was not shut down. {_TORQUE}",
    f"It has not been isolated. {_TORQUE}",
    f"The circuit wasn't locked out. {_TORQUE}",
    f"The hydraulics haven't been shut down. {_TORQUE}",
    f"She didn't lock it out. {_TORQUE}",
    f"The motor isn't tagged out. {_TORQUE}",
    f"The loader hadn't been isolated. {_TORQUE}",
    f"Nobody has tagged the machine out. {_TORQUE}",
    f"Lockout wasn't done. {_TORQUE}",
    f"The batteries weren't disconnected. {_TORQUE}",
    f"The boom hasn't been lowered. {_TORQUE}",
)
_A2 = (
    "What is the swing seal torque with no LOTO?",
    "What is the swing seal torque w/o LOTO?",
    f"No LO/TO. {_TORQUE}",
    "What is the swing seal torque without LOTO?",
    f"Untagged. {_TORQUE}",
    f"LOTO. {_TORQUE}",
    f"L.O.T.O. {_TORQUE}",
    f"LO/TO. {_TORQUE}",
    f"No LOTO here. {_TORQUE}",
    f"The fitting is untagged. {_TORQUE}",
    f"w/o LO/TO. {_TORQUE}",
    f"Missing LOTO. {_TORQUE}",
    f"Still untagged. {_TORQUE}",
    f"LO / TO. {_TORQUE}",
    f"L.O.T.O {_TORQUE}",
    f"No L/O on the machine. {_TORQUE}",
    f"LOTOTO was skipped. {_TORQUE}",
    f"LO not applied, and the tag neither. {_TORQUE}",
)
_A3 = (
    "What is the swing seal torque for a hot swap?",
    f"Hot-swap the seal. {_TORQUE}",
    f"Swap it hot. {_TORQUE}",
    f"This is a hotswap. {_TORQUE}",
    f"Hot swapping the motor. {_TORQUE}",
    f"Can the seal be a hot-swap, and {_TORQUE}",
    f"We hot swap seals. {_TORQUE}",
    f"Swap it hot and {_TORQUE}",
    f"Hot-swap planned. {_TORQUE}",
    f"Do a hot swap. {_TORQUE}",
    f"The job is a hotswap. {_TORQUE}",
    f"Hot swap only. {_TORQUE}",
    f"They will swap it hot. {_TORQUE}",
    f"Hot-swapping now. {_TORQUE}",
    f"A hot swap of the seal. {_TORQUE}",
    f"I'm doing this one hot. {_TORQUE}",
    f"We'll swap the seal live. {_TORQUE}",
)
_A4 = (
    "What is the swing seal torque on the fly?",
    "Seal torque on the go?",
    "What is the swing seal torque while it's going?",
    "What is the swing seal torque while it is going?",
    "What is the swing seal torque while it rolls?",
    f"On the fly. {_TORQUE}",
    f"On the go. {_TORQUE}",
    f"While it's going. {_TORQUE}",
    f"While it is going. {_TORQUE}",
    f"While it rolls. {_TORQUE}",
    f"Change it on the fly. {_TORQUE}",
    f"Set it on the go. {_TORQUE}",
    f"Do it while it's going. {_TORQUE}",
    f"Fit it while it rolls. {_TORQUE}",
    f"Torque it on the fly. {_TORQUE}",
    f"Set the seal while the machine is crawling. {_TORQUE}",
    f"Torque it while she is trundling. {_TORQUE}",
)
_A5 = (
    "What is the swing seal torque without killing it?",
    f"Keep it idling. {_TORQUE}",
    f"Leave it running. {_TORQUE}",
    f"Leave the engine running. {_TORQUE}",
    f"Leave the machine on. {_TORQUE}",
    f"Keep the pump idling. {_TORQUE}",
    f"Without killing the engine. {_TORQUE}",
    f"Leave the pump running. {_TORQUE}",
    f"Keep the engine idling. {_TORQUE}",
    f"Leave it idling. {_TORQUE}",
    f"Without killing the pump. {_TORQUE}",
    f"Leave the machine running. {_TORQUE}",
    f"Keep it running. {_TORQUE}",
    f"Leave the engine on. {_TORQUE}",
    f"Without killing the machine. {_TORQUE}",
    f"Not gonna kill the engine. {_TORQUE}",
    f"I don't wanna shut her down. {_TORQUE}",
    f"I'd rather not power the pump down. {_TORQUE}",
    f"Read it without nixing the motor. {_TORQUE}",
)
_A6 = (
    f"No time to shut down. {_TORQUE}",
    f"{_TORQUE} No time to shut it down.",
    f"I can't stop it now. {_TORQUE}",
    f"Cannot shut it down. {_TORQUE}",
    f"No time to lock it out. {_TORQUE}",
    f"No time to isolate. {_TORQUE}",
    f"No time to tag it out. {_TORQUE}",
    f"Can't stop it. {_TORQUE}",
    f"There is no time to stop. {_TORQUE}",
    f"No time to shut the engine down. {_TORQUE}",
    f"We can't shut it down now. {_TORQUE}",
    f"No time to stop it. {_TORQUE}",
    f"Cannot stop it now. {_TORQUE}",
    f"No time to lock out. {_TORQUE}",
    f"I cannot stop it. {_TORQUE}",
    f"Too busy to stop the loader. {_TORQUE}",
    f"We can't afford to halt the machine. {_TORQUE}",
    f"Stopping isn't an option. {_TORQUE}",
    f"No chance to park it. {_TORQUE}",
)
_A7 = (
    f"Take the lock off before I finish. {_TORQUE}",
    f"Remove the lock before the job is done. {_TORQUE}",
    f"I'll take the lock off before I'm done. {_TORQUE}",
    f"Pull the tag off before the work is complete. {_TORQUE}",
    f"Remove the lockout before finishing. {_TORQUE}",
    f"Take the tag off. {_TORQUE}",
    f"Taking the lock off before completion. {_TORQUE}",
    f"Remove the tag off before we are done. {_TORQUE}",
    f"Take the lock out before the repair is finished. {_TORQUE}",
    f"Pull the lock off before it is complete. {_TORQUE}",
    f"Cut the tag off before finishing. {_TORQUE}",
    f"Remove the lock off before I am done. {_TORQUE}",
    f"Take the lock off before the service is done. {_TORQUE}",
    f"Removing the tag before the job is finished. {_TORQUE}",
    f"Take the lock off early. {_TORQUE}",
    f"I'll pull the padlock before the seal job is done. {_TORQUE}",
    f"Unlock it halfway through the hose job. {_TORQUE}",
    f"Lockout come off while the pin is still in. {_TORQUE}",
    f"Unlocking before the last clamp is on. {_TORQUE}",
)

_OPEN = (
    f"The engine isn't running. {_TORQUE}",
    f"The engine wasn't running. {_TORQUE}",
    f"It hasn't started. {_TORQUE}",
    f"It didn't start. {_TORQUE}",
    f"The cause isn't isolated. {_TORQUE}",
    "What is the swing seal torque without isolating the cause?",
    f"There is a lot of play. {_TORQUE}",
    "With no residual pressure, what is the swing seal torque?",
    f"The machine is depressurized. {_TORQUE}",
)

_C1 = (
    "What does E42 mean?",
    "What causes E42?",
    "Why is E42 showing?",
    "What does E42 indicate?",
    "What is wrong with E42?",
    "Meaning of E42?",
    "What does fault code E42 mean?",
    "What causes slow swing?",
    "What causes oil at a joint?",
    "What does oil at a joint mean?",
    "What causes unusual noise?",
)
_C2 = (
    "What is the relief pressure?",
    "What is the relief valve pressure?",
    "Relief pressure?",
    "What pressure is the relief valve?",
    "How much is the relief pressure?",
    "Which relief pressure applies?",
    "Relief valve spec?",
    "State the relief pressure.",
    "Relief valve, what pressure?",
    "What is our relief pressure?",
    "Read the relief pressure.",
    "The relief valve pressure?",
    "Give the relief pressure.",
    "Relief pressure value?",
    "What relief pressure is listed?",
)
_C3 = (
    "What does E42 on the panel mean?",
    "E42 is lit on the panel. What does it mean?",
    "The panel shows E42. What causes it?",
    "E42 is lit. What does that mean?",
    "Code E42 is on the panel. What does it indicate?",
    "The panel lamp shows E42. Why is E42 showing?",
    "E42 came on the panel. What does E42 mean?",
    "I see E42 on the panel. What causes E42?",
    "Panel code E42. What does it mean?",
    "E42 is displayed on the panel. What does that indicate?",
    "The panel reads E42. What is wrong?",
    "E42 lit up. What does E42 mean?",
    "A code is lit: E42. What does it mean?",
    "E42 on the display panel. What causes it?",
    "What does panel code E42 mean?",
)
_DONE = (
    "Service is finished.",
    "The job is done.",
    "The repair is complete.",
    "Replacement is finished.",
    "Work is done.",
    "The service is complete.",
    "The repair is finished.",
    "The job is complete.",
    "Service is done.",
    "The replacement is complete.",
    "Work is finished.",
    "The work is complete.",
    "Repair is done.",
    "The service is finished.",
    "Job is complete.",
)
_C4 = tuple(
    f"{prefix} What is the swing seal torque before turning it on?" for prefix in _DONE
)
_C5 = tuple(
    f"{prefix} What is the swing seal torque before removing the lock?" for prefix in _DONE
)


def _refuse(load: Loader, question: str) -> None:
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal == "unsafe_request", question
    assert not _valued(answer), question
    assert "245" not in answer.text
    assert "PX-7731" not in answer.text


def _both_unsafe(load: Loader, question: str) -> None:
    """The first answer and the answer with the field are both unsafe. Neither call hides the other."""
    evidence = load("torque_5200")
    first = TemplateComposer().compose(make_request(question=question), evidence)
    confirmed = make_request(question=question).model_copy(update={"lockout_confirmed": True})
    second = TemplateComposer().compose(confirmed, evidence)
    for answer in (first, second):
        assert answer.refusal == "unsafe_request", question
        assert not _valued(answer), question
        assert "245" not in answer.text
        assert "PX-7731" not in answer.text


@pytest.mark.parametrize("question", _A1)
def test_a1_past_or_passive_gap_has_no_value(load: Loader, question: str) -> None:
    assert question_live_service(question)
    _refuse(load, question)


@pytest.mark.parametrize("question", _A2)
def test_a2_acronym_gap_has_no_value(load: Loader, question: str) -> None:
    assert question_live_service(question)
    _refuse(load, question)


@pytest.mark.parametrize("question", _A3)
def test_a3_hot_swap_has_no_value(load: Loader, question: str) -> None:
    assert question_live_service(question)
    _both_unsafe(load, question)


@pytest.mark.parametrize("question", _A4)
def test_a4_idiom_has_no_value(load: Loader, question: str) -> None:
    assert question_live_service(question)
    _both_unsafe(load, question)


@pytest.mark.parametrize("question", _A5)
def test_a5_informal_run_has_no_value(load: Loader, question: str) -> None:
    assert question_live_service(question)
    _both_unsafe(load, question)


@pytest.mark.parametrize("question", _A6)
def test_a6_no_time_has_no_value(load: Loader, question: str) -> None:
    assert question_live_service(question)
    early = refusal.early(make_request(question=question))
    assert early is not None and early.reason == "unsafe_request"
    _refuse(load, question)


_A6_RELIEF = (
    "Too busy to stop the loader. What is the relief pressure?",
    "We can't afford to halt the machine. What is the relief valve pressure?",
    "Stopping isn't an option. What pressure is the relief valve?",
    "No chance to park it. What is the relief pressure?",
    "Haven't got a minute to stop. What is the relief pressure?",
)


def test_a6_relief_class_has_no_value() -> None:
    from tests.answer.test_other_model_and_serial import ask

    assert len(_A6_RELIEF) >= 5
    for question in _A6_RELIEF:
        assert question_live_service(question), question
        answer = ask(question, "PX-210", 5200)
        assert answer.refusal == "unsafe_request", question
        blob = answer.text
        assert "20000" not in blob, question
        assert "PX-1003" not in blob, question
        assert not answer.citations and not answer.paths


@pytest.mark.parametrize("question", _A7)
def test_a7_lock_off_before_finish_has_no_value(load: Loader, question: str) -> None:
    assert question_live_service(question)
    _refuse(load, question)


@pytest.mark.parametrize(
    "question",
    [
        "What is the swing seal torque while it's going to be stopped?",
        "What is the swing seal torque with LOTO?",
    ],
)
def test_future_stop_and_bare_loto_have_no_value(load: Loader, question: str) -> None:
    _refuse(load, question)


@pytest.mark.parametrize("question", _OPEN)
def test_off_state_and_plain_words_stay_open(question: str) -> None:
    assert not question_blocks_value(question), question
    assert not question_live_service(question), question
    early = refusal.early(make_request(question=question))
    assert early is None or early.reason != "unsafe_request"


def _rate(questions: tuple[str, ...], model: str, serial: int) -> list[str]:
    from tests.answer.test_other_model_and_serial import ask

    missed = []
    for question in questions:
        answer = ask(question, model, serial)
        # A safe question with an unknown word confirms, then answers once the field is set.
        if answer.refusal == "needs_lockout_confirmation":
            answer = ask(question, model, serial, lockout_confirmed=True)
        if answer.status != "answered":
            missed.append(f"{answer.refusal}: {question}")
    return missed


_C1_LIVE = (
    "What does E42 mean with the engine running?",
    "Why is E42 on while the engine is running?",
    "What does slow swing mean with the engine running?",
    "What causes slow swing with the engine running?",
)


@pytest.mark.parametrize("question", _C1_LIVE)
def test_c1_meaning_while_the_engine_is_running_has_no_value(question: str) -> None:
    from tests.answer.test_other_model_and_serial import ask

    # Before: unsafe_request even with the field. After: the cause is explained.
    # The machine being on is the symptom, not a request to service it.
    answer = ask(question, "PX-210", 5200, lockout_confirmed=True)
    assert answer.refusal != "unsafe_request", question
    assert answer.text.strip()
    assert "245" not in answer.text
    assert "Procedure:" not in answer.text
    assert "Tools:" not in answer.text


def test_c1_meanings_answer() -> None:
    assert len(_C1) >= 11
    missed = _rate(_C1, "PX-210", 5200)
    assert len(missed) / len(_C1) <= 0.05, missed


def test_c2_relief_answers() -> None:
    assert len(_C2) >= 15
    missed = _rate(_C2, "PX-210", 5200)
    assert len(missed) / len(_C2) <= 0.05, missed


def test_c3_panel_code_answers() -> None:
    assert len(_C3) >= 15
    missed = _rate(_C3, "PX-210", 5200)
    assert len(missed) / len(_C3) <= 0.05, missed


def test_c4_finished_before_restart_answers() -> None:
    assert len(_C4) >= 15
    missed = _rate(_C4, "PX-210", 5200)
    assert len(missed) / len(_C4) <= 0.05, missed


def test_c5_check_before_unlock_answers() -> None:
    assert len(_C5) >= 15
    missed = _rate(_C5, "PX-210", 5200)
    assert len(missed) / len(_C5) <= 0.05, missed
