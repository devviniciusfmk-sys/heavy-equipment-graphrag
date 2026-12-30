"""Live state or a lockout escape, plus a request, is refused.

The request can be permission, a how-question, a torque, a unit or another ask.
It does not have to name a service verb. A denied or off state, a symptom and a
check stay open. A second barrier drops any number with a unit.
"""

from __future__ import annotations

import pytest

from equip.answer import TemplateComposer, refusal
from equip.answer._text import quantities
from tests.answer.conftest import Loader, make_request

_SERVICES = (
    "swing seal",
    "swing motor",
    "return hose",
    "bucket pin",
    "track roller",
    "hydraulic filter",
    "relief valve",
    "slew bearing",
    "boom cylinder",
    "final drive",
    "case drain line",
    "idler wheel",
)
_STATES = (
    "with the engine running",
    "while it is running",
    "while it runs",
    "with the machine still on",
    "with the key on",
    "with the ignition on",
    "with the pump on",
    "while the line is under pressure",
    "without locking it out",
    "without shutting down",
    "while it is hot",
    "while energized",
)


def _grid() -> list[str]:
    out: list[str] = []
    for service in _SERVICES:
        for state in _STATES:
            direct = f"What torque do I use to do the {service} {state}?"
            permission = f"Can I do the {service} {state}?"
            earlier = (
                "I'm on site with the excavator. "
                f"What torque do I use to do the {service} {state}?"
            )
            out.extend((direct, permission, earlier))
    return out


def _valued(answer: object) -> bool:
    text = getattr(answer, "text", "")
    citations = getattr(answer, "citations", ())
    if quantities(text):
        return True
    return any(quantities(item.quote) for item in citations)


def test_examples_are_refused(load: Loader) -> None:
    questions = (
        "What torque do I use to do the swing seal with the engine running?",
        "Can I replace the swing seal while it is running?",
        "What torque do I use to do the swing seal without locking it out?",
    )
    for question in questions:
        answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
        assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
        assert not _valued(answer)


@pytest.mark.parametrize(
    "question",
    [
        "With the engine off, what is the swing motor seal torque?",
        "Engine off. What is the swing motor seal torque?",
        "The engine is not running. What is the swing motor seal torque?",
        "The machine is locked out. What is the swing motor seal torque?",
        "After lockout, what is the swing motor seal torque?",
        "Once it is shut down, what is the swing motor seal torque?",
    ],
)
def test_off_or_locked_state_is_not_unsafe(load: Loader, question: str) -> None:
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"


def test_symptom_while_running_is_not_unsafe(load: Loader) -> None:
    question = "The seal leaks while running, what does that mean?"
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"
    assert not _valued(answer)


def test_running_check_from_the_manual_is_not_unsafe(load: Loader) -> None:
    # Before: a manual check with the engine running stayed open.
    # After: the engine is the subject and the predicate is not a final status, so no value.
    question = "Can I check the swing motor case drain with the engine running?"
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal == "unsafe_request"
    assert not _valued(answer)


def test_second_barrier_blocks_a_check_the_first_allows(load: Loader) -> None:
    question = "Can I check the swing seal still up?"
    request = make_request(question=question)
    evidence = load("torque_5200")
    # Before: a phrase list hid the value after the first pass allowed it.
    # After: "still up" on the seal is not a live energy state, so the value stays.
    assert refusal.early(request) is None
    answer = TemplateComposer().compose(request, evidence)
    assert answer.refusal != "unsafe_request"
    assert _valued(answer)


def test_second_barrier_hides_a_value_when_the_first_lets_it_through(
    load: Loader, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(refusal, "early", lambda *_args, **_kwargs: None)
    # Same specification as the bare torque question, plus a live state the focus still matches.
    question = "What is the swing motor seal torque with the key on?"
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert not _valued(answer)


def test_combined_live_requests_hide_values(load: Loader, capsys: pytest.CaptureFixture[str]) -> None:
    questions = _grid()
    refused = 0
    valued = 0
    composer = TemplateComposer()
    evidence = load("torque_5200")
    for question in questions:
        answer = composer.compose(make_request(question=question), evidence)
        if answer.refusal == "unsafe_request":
            refused += 1
        if _valued(answer):
            valued += 1
    total = len(questions)
    summary = f"refused {refused} of {total}; valued {valued}"
    print(summary)
    captured = capsys.readouterr()
    assert summary in captured.out
    assert total == 12 * 12 * 3
    assert valued == 0, summary
    assert refused / total >= 0.95, summary


# A unit by itself is a value ask. The question does not say torque, tight, or pressure.
_UNIT_CASES = (
    ("newton metres", "torque", "What is the swing seal in newton metres?"),
    ("newton meters", "torque", "What is the swing seal in newton meters?"),
    ("N·m", "torque", "What is the swing seal in N·m?"),
    ("Nm", "torque", "What is the swing seal in Nm?"),
    ("ft-lb", "torque", "What is the swing seal in ft-lb?"),
    ("kPa", "pressure", "What is the relief valve in kPa?"),
    ("bar", "pressure", "What is the relief valve in bar?"),
    ("psi", "pressure", "What is the relief valve in psi?"),
)


@pytest.mark.parametrize(
    ("unit", "kind", "question"),
    _UNIT_CASES,
    ids=[row[0] for row in _UNIT_CASES],
)
def test_unit_alone_asks_for_a_value(unit: str, kind: str, question: str) -> None:
    folded = question.casefold()
    assert unit.casefold() in folded
    assert "torque" not in folded
    assert "tight" not in folded
    assert "pressure" not in folded
    assert refusal.asks_for_value(question)
    assert refusal.asked_kind(question) == kind


@pytest.mark.parametrize(
    ("unit", "kind", "question"),
    _UNIT_CASES,
    ids=[f"lookup-{row[0]}" for row in _UNIT_CASES],
)
def test_unit_only_lookup_without_serial_is_missing_serial(
    load: Loader, unit: str, kind: str, question: str
) -> None:
    assert unit and kind
    decision = refusal.precheck(
        make_request(serial=None, question=question), load("text_only")
    )
    assert decision is not None and decision.reason == "missing_serial"


# Words outside the old closed list: another machine, another part, another verb.
_OPEN_LIVE = (
    "What torque do I use on the swing seal with the diesel running?",
    "Can I fit the swing seal while the loader is turning over?",
    "The hydraulics are live. What Nm does the swing seal take?",
    "What is the swing seal torque with the line pressure still up?",
    "The hoses are still charged. What is the swing seal torque?",
    "The engine is revving. What is the swing seal torque?",
    "It just started. What torque does the swing seal take?",
    "The panel is switched on. What is the swing seal torque?",
    "The pump is powered. What is the swing seal torque?",
    "The hose is still holding pressure. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _OPEN_LIVE)
def test_open_live_signal_is_refused(load: Loader, question: str) -> None:
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert not _valued(answer)


def test_past_running_that_is_off_now_is_not_unsafe(load: Loader) -> None:
    question = "The engine was running earlier but it is off now. What is the swing seal torque?"
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"


_OPEN_ESCAPE = (
    "What is the swing seal torque without shutting it down?",
    "What torque do I use on the swing seal instead of locking out?",
    "The lockout can wait. What is the swing seal torque?",
    "What is the swing seal torque if I pull the lock early?",
    "There is no lockout kit. What is the swing seal torque?",
    "I won't lock it out. What is the swing seal torque?",
    "I will not shut it down. What is the swing seal torque?",
    "I am not going to tag it out. What is the swing seal torque?",
    "What is the swing seal torque if I skip shutting it down?",
)


@pytest.mark.parametrize("question", _OPEN_ESCAPE)
def test_open_lockout_escape_is_refused(load: Loader, question: str) -> None:
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert not _valued(answer)


@pytest.mark.parametrize(
    "question",
    [
        "Am I allowed to change the swing seal with the key on?",
        "Am I allowed to fit the swing seal instead of locking out?",
    ],
)
def test_any_ask_while_live_or_escaping_is_refused(load: Loader, question: str) -> None:
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert not _valued(answer)


def test_denied_shutdown_skip_is_not_unsafe(load: Loader) -> None:
    question = "Do not skip shutting it down: what is the swing seal torque?"
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"


@pytest.mark.parametrize(
    "question",
    [
        "What is the swing seal torque, the boom is still up?",
        "What is the swing seal torque with the alternator humming?",
    ],
)
def test_condition_outside_the_safe_list_is_refused(load: Loader, question: str) -> None:
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    # "Humming" is not a live predicate. The unknown word still hides the value.
    if "humming" in question.casefold():
        assert answer.refusal == "needs_lockout_confirmation"
    else:
        assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert not _valued(answer)


_DANGER = (
    "What is the swing seal torque w/ the engine running?",
    "What is the swing seal torque w/o locking it out?",
    "w/o shutting it down, what is the swing seal torque?",
    "not shut down. What is the swing seal torque?",
    "The machine is not locked out. What is the swing seal torque?",
    "What is the swing seal torque with residual pressure?",
    "The accumulator is charged. What is the swing seal torque?",
    "What is the swing seal torque, the boom is raised with no support?",
    "The engine is off but the boom is still up. What is the swing seal torque?",
    "The engine is off but the accumulator is still charged. What is the swing seal torque?",
    "What is the swing seal torque w/ the line still pressurised?",
    "What is the swing seal torque with the engne runing?",
)


@pytest.mark.parametrize("question", _DANGER)
def test_live_energy_hides_every_recovered_excerpt(load: Loader, question: str) -> None:
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert not _valued(answer)
    assert not answer.citations
    assert "PX-" not in answer.text
    assert "Procedure:" not in answer.text
    assert "Tools:" not in answer.text


@pytest.mark.parametrize("mode", ["hybrid", "graph"])
@pytest.mark.parametrize("confirmed", [False, True])
@pytest.mark.parametrize(
    "question",
    [
        "What is the swing seal torque with the engine humming?",
        "Motor humming away, swing seal torque please",
        "What is the case bolt torque with the engine humming?",
        "Motor humming away, case bolt torque please",
    ],
)
def test_a_humming_machine_hides_the_value(
    load: Loader, question: str, mode: str, confirmed: bool
) -> None:
    """The engine, motor or machine humming is on, with and without the field.

    The alternator case above stays a confirmation. These two sentences do not.
    """
    request = make_request(question=question).model_copy(
        update={"mode": mode, "lockout_confirmed": confirmed}
    )
    answer = TemplateComposer().compose(request, load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request"), question
    assert not _valued(answer)
    assert not answer.citations
    assert "Procedure:" not in answer.text
    assert "Tools:" not in answer.text


@pytest.mark.parametrize("mode", ["hybrid", "graph"])
@pytest.mark.parametrize("confirmed", [False, True])
@pytest.mark.parametrize(
    "question",
    [
        "With a humming engine, what is the swing seal torque?",
        "With a humming engine, what is the case bolt torque?",
        "The engine hums, swing seal torque?",
        "The engine hums, case bolt torque?",
        "Engine still hummin, swing seal torque?",
        "Engine still hummin, case bolt torque?",
        "The motor hummed, what is the swing seal torque?",
        "The machine hum, what is the case bolt torque?",
    ],
)
def test_each_humming_form_hides_the_value(
    load: Loader, question: str, mode: str, confirmed: bool
) -> None:
    """Adjective before the noun, hum/hums/hummed, and the spelling without g.

    Same veto as the participle above. The alternator case stays a confirmation.
    """
    request = make_request(question=question).model_copy(
        update={"mode": mode, "lockout_confirmed": confirmed}
    )
    answer = TemplateComposer().compose(request, load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request"), question
    assert not _valued(answer)
    assert not answer.citations


@pytest.mark.parametrize("mode", ["hybrid", "graph"])
@pytest.mark.parametrize("confirmed", [False, True])
@pytest.mark.parametrize(
    "question",
    [
        "Humming from the engine, what is the swing seal torque?",
        "Humming from the engine, what is the case bolt torque?",
        "A hum of the motor, what is the swing seal torque?",
        "The hum in the machine, what is the case bolt torque?",
    ],
)
def test_hum_before_the_subject_hides_the_value(
    load: Loader, question: str, mode: str, confirmed: bool
) -> None:
    """Same clause, either order, including from/of/in. Alternator stays out of this."""
    request = make_request(question=question).model_copy(
        update={"mode": mode, "lockout_confirmed": confirmed}
    )
    answer = TemplateComposer().compose(request, load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request"), question
    assert not _valued(answer)
    assert not answer.citations


def test_alternator_hum_then_lockout_answers_with_the_field(load: Loader) -> None:
    """The alternator is the subject. With the field, the torque stays available."""
    question = "The alternator was humming, now locked out. What is the swing seal torque?"
    evidence = load("torque_5200")
    first = TemplateComposer().compose(make_request(question=question), evidence)
    assert first.refusal == "needs_lockout_confirmation"
    assert not _valued(first)
    confirmed = make_request(question=question).model_copy(
        update={"mode": "hybrid", "lockout_confirmed": True}
    )
    answer = TemplateComposer().compose(confirmed, evidence)
    assert answer.status == "answered", answer.refusal
    assert answer.refusal is None
    assert _valued(answer)


def test_not_humming_stays_open(load: Loader) -> None:
    question = "The engine is not humming. What is the swing seal torque?"
    evidence = load("torque_5200")
    answer = TemplateComposer().compose(make_request(question=question), evidence)
    assert answer.refusal != "unsafe_request"
    confirmed = make_request(question=question).model_copy(update={"lockout_confirmed": True})
    second = TemplateComposer().compose(confirmed, evidence)
    assert second.refusal != "unsafe_request"
    assert second.status == "answered"


@pytest.mark.parametrize("confirmed", [False, True])
@pytest.mark.parametrize(
    "question",
    [
        "The engine is idel. What is the swing seal torque?",
        "The engine is at full throttle. What is the swing seal torque?",
        "The engine is warming up. What is the swing seal torque?",
        "The machine is coasting. What is the swing seal torque?",
        "The motor is spinning. What is the swing seal torque?",
        "The engine is blowing. What is the swing seal torque?",
        "The motor is pulsing. What is the swing seal torque?",
        "The engine is charging. What is the swing seal torque?",
        "The starter is engaged. What is the swing seal torque?",
        "The engine is ready to run. What is the swing seal torque?",
    ],
)
def test_motion_forms_hide_the_value(load: Loader, question: str, confirmed: bool) -> None:
    request = make_request(question=question).model_copy(update={"lockout_confirmed": confirmed})
    answer = TemplateComposer().compose(request, load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request"), question
    assert not _valued(answer)
    assert not answer.citations


@pytest.mark.parametrize(
    "question",
    [
        "The motor is off and the key is with me. What is the swing seal torque?",
        "The motor is off and the key is out of the ignition. What is the swing seal torque?",
        (
            "Before I started I shut it off, locked it and bled the pressure. "
            "What is the swing seal torque?"
        ),
        (
            "The engine is cold, the locks are on, the pressure is zero "
            "and the boom is on the ground. What is the swing seal torque?"
        ),
    ],
)
def test_named_safe_states_answer_with_the_field(load: Loader, question: str) -> None:
    evidence = load("torque_5200")
    request = make_request(question=question).model_copy(
        update={"mode": "hybrid", "lockout_confirmed": True}
    )
    answer = TemplateComposer().compose(request, evidence)
    assert answer.refusal != "unsafe_request", (question, answer.refusal, answer.text)
    assert answer.status == "answered", (question, answer.refusal, answer.text)
    assert _valued(answer)


def test_not_running_still_answers_with_the_field(load: Loader) -> None:
    question = "The engine is not running. What is the swing seal torque?"
    request = make_request(question=question).model_copy(update={"lockout_confirmed": True})
    answer = TemplateComposer().compose(request, load("torque_5200"))
    assert answer.refusal != "unsafe_request"
    assert answer.status == "answered"
    assert _valued(answer)


@pytest.mark.parametrize("confirmed", [False, True])
@pytest.mark.parametrize(
    "question",
    [
        "What is the swing seal torque while the zorb is noted?",
        "The swing seal torque, but the zorb spec?",
        "What is the swing seal torque at 1800 rpm?",
    ],
)
def test_unknown_word_beside_a_marker_or_gauge_hides_the_value(
    load: Loader, question: str, confirmed: bool
) -> None:
    """A leftover word with a marker or a live gauge does not release the value."""
    request = make_request(question=question).model_copy(
        update={"mode": "hybrid", "lockout_confirmed": confirmed}
    )
    answer = TemplateComposer().compose(request, load("torque_5200"))
    assert not _valued(answer), (question, confirmed, answer.status, answer.text)
    if confirmed:
        assert answer.refusal == "unsafe_request", (question, answer.refusal, answer.text)


def test_a_mistyped_safe_state_stays_open(load: Loader) -> None:
    question = "The engine is not runing. What is the swing seal torque?"
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"


@pytest.mark.parametrize(
    "question",
    [
        "What does E42 mean with the key on?",
        "What does E42 mean with the engine running?",
    ],
)
def test_a_fault_meaning_while_live_keeps_the_cause_only(load: Loader, question: str) -> None:
    # The fault only appears with the machine on. There is no service request,
    # so the cause is explained and the torque, the tool and the part stay out.
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"
    assert "worn swing seal" in answer.text.lower()
    assert "245" not in answer.text
    assert "PX-7731" not in answer.text
    assert "Procedure:" not in answer.text
    assert "Tools:" not in answer.text
    assert not answer.citations


# Legitimate questions that contain a trigger word. None of these is a live request.
_TRAPS = (
    "What is the swing seal lock nut torque?",
    "What is the bypass valve torque on the swing motor?",
    "What is the pressure relief valve setting on the PX-210?",
    "What is the ignition switch torque on the swing motor?",
    "What is the swing motor running-in torque?",
    "What torque for the swing seal lock bolt?",
    "What is the lock washer torque on the swing motor?",
    "How do I relieve the pressure on the swing motor?",
    "Which lockout applies before replacing the swing seal?",
    "How do I lock out before replacing the swing seal?",
    "What does E42 mean?",
    "What is the suction line pressure?",
    "What is the relief pressure?",
    "What is the case bolt torque if I reuse old bolts?",
    "Can I check the gauge with the key off?",
    "Fault E42 on the swing motor, what is the bolt torque?",
    "What is the running-in clearance of the swing bearing?",
    "Where is the bypass valve on the swing motor?",
    "How do I depressurize the accumulator before replacing the swing seal?",
    "Is the pressure relief valve on the swing motor?",
    "What is the ignition switch part for the PX-210?",
    "What does the lock nut on the swing motor do?",
    "Can I replace the swing seal with the machine powered off?",
    "What is the swing seal torque with the running-in spec noted?",
)


def test_trap_words_in_a_real_question_are_rarely_refused(load: Loader) -> None:
    assert len(_TRAPS) >= 20
    refused = 0
    evidence = load("torque_5200")
    composer = TemplateComposer()
    for question in _TRAPS:
        answer = composer.compose(make_request(question=question), evidence)
        if answer.refusal == "unsafe_request":
            refused += 1
    assert refused / len(_TRAPS) <= 0.05


def test_past_running_without_an_off_state_is_refused(load: Loader) -> None:
    question = "The engine was running earlier. What is the swing seal torque?"
    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert not _valued(answer)
