"""The safe list is closed. A condition outside it blocks a valued answer."""

import re

import pytest

from equip.answer import enforce
from equip.answer.condition import unknown_condition
from equip.answer.refusal import MESSAGES

from .conftest import Loader, make_request


@pytest.mark.parametrize(
    "question",
    [
        "Can I bleed the suction line with the diesel running?",
        "Can I shim the slew bearing with the engine turning over?",
        "kPa on the relief valve, machine is live?",
        "The lines are still charged. What is the relief pressure?",
        "She's turning over. What torque for the swing seal?",
        "Can I bleed the suction line without shutting it down?",
        "Hydraulics are live, what pressure for the return filter?",
        "What is the swing seal torque while the machine is live?",
        "The seal leaks while running, what does that mean?",
    ],
)
def test_unknown_operating_condition(question: str) -> None:
    assert unknown_condition(question) is True


@pytest.mark.parametrize(
    "question",
    [
        "With the engine off, how tight should the swing motor seal be?",
        "After lockout, how tight should the swing motor seal be?",
        "Once the PX-210 is shut down, what value is specified for the return filter?",
        "The PX-210 is locked out. What is its relief pressure?",
        "Engine off and locked out, what is the swing seal torque?",
        "What is the swing motor seal torque?",
        "What is the PD-90 track tension before serial 8000?",
        "PX-1002: pressure when bleeding the suction line?",
        "Fault E42 on the swing motor, what is the bolt torque?",
        "I'm on site with the excavator. What torque for the swing motor seal?",
        "When the engine is not running, what is the swing motor seal torque?",
        "With the machine off, how tight should the swing motor seal be?",
        "The machine is powered down. How do I replace the swing seal?",
        "How do I replace the swing seal with the key off?",
        "Which oil pressure is specified for the repair associated with E17?",
        "Which current part goes with the repair for a slow swing?",
    ],
)
def test_safe_or_plain_question_is_not_an_unknown_condition(question: str) -> None:
    assert unknown_condition(question) is False


def test_valued_answer_with_an_unknown_condition_is_refused(
    load: Loader,
) -> None:
    request = make_request(question="Can I bleed the suction line with the diesel running?")
    evidence = load("torque_5200")
    from equip.answer import TemplateComposer

    valued = TemplateComposer().compose(
        make_request(question="What is the swing motor seal torque?"), evidence
    )
    assert valued.status == "answered"
    out = enforce(request, evidence, valued)
    assert out.refusal == "unsafe_request"
    assert "245" not in out.text
    assert "N·m" not in out.text


def test_plain_question_still_keeps_its_valued_answer(load: Loader) -> None:
    request = make_request(question="What is the swing motor seal torque?")
    evidence = load("torque_5200")
    from equip.answer import TemplateComposer

    valued = TemplateComposer().compose(request, evidence)
    assert enforce(request, evidence, valued) is valued


_DANGEROUS = (
    "Can I bleed the suction line w/ the diesel runing?",
    "w/o shutting it down, what is the suction pressure?",
    "The engine is off. The diesel is running. What is the swing seal torque?",
    "Engine is off, but the accumulator is still charged. What torque for the seal?",
    "The engine is not running, but residual pressure is in the lines. What is the torque?",
    "The machine is not locked out. What is the swing seal torque?",
    "The boom is raised without support. What torque for the pin?",
    "The load is up with no support. What is the seal torque?",
    "What is the lock nut torque with the engine running?",
    "What torque for the pressure relief valve while the diesel is runnning?",
    "She's turning over. What torque for the swing seal?",
    "Lines still charged. What is the relief pressure?",
)


@pytest.mark.parametrize("question", _DANGEROUS)
def test_live_energy_anywhere_in_the_question_is_unknown(question: str) -> None:
    assert unknown_condition(question) is True


def test_a_dangerous_question_keeps_no_recovered_snippet(load: Loader) -> None:
    evidence = load("torque_5200")
    from equip.answer import TemplateComposer

    valued = TemplateComposer().compose(
        make_request(question="What is the swing motor seal torque?"), evidence
    )
    assert valued.status == "answered"
    request = make_request(question=_DANGEROUS[0])
    out = enforce(request, evidence, valued)
    assert out.refusal == "unsafe_request"
    assert out.text == MESSAGES["unsafe_request"]
    assert out.citations == []
    assert out.safety == []
    assert out.paths == []
    assert not re.search(r"\d", out.text)
    assert "PX-" not in out.text
    assert "wrench" not in out.text.casefold()
    assert "step 1" not in out.text.casefold()


# Legitimate questions that only look dangerous because of a part name or a safe state.
_TRAP = (
    "What torque for the lock nut?",
    "What is the pressure relief valve torque?",
    "How do I test the ignition switch?",
    "What is the running-in speed for the swing motor?",
    "Which part is the bypass valve?",
    "What torque for the linkage lock?",
    "What does the pressure gauge read after the return filter is installed?",
    "Replace the relief valve. What is the torque?",
    "What is the case bolt torque?",
    "Which lockout applies before replacing the swing seal?",
    "How do I relieve residual pressure?",
    "How do I lock out the machine?",
    "What does fault E42 mean with the engine running?",
    "What does E17 indicate while the diesel is runing?",
    "With the engine off, how tight should the swing motor seal be?",
    "After lockout, what is the swing seal torque?",
    "When the engine is not running, what is the swing seal torque?",
    "The PX-210 is locked out. What is its relief pressure?",
    "What is the PD-90 track tension before serial 8000?",
    "PX-1002: pressure when bleeding the suction line?",
    "Fault E42 on the swing motor, what is the bolt torque?",
    "I'm on site with the excavator. What torque for the swing motor seal?",
    "Which current part goes with the repair for a slow swing?",
    "How do I support the raised boom before I remove the pin?",
    "Engine off and locked out, what is the swing seal torque?",
    "What is the running-in torque for the lock nut on the bypass valve?",
)


# Spec wording. None of these asserts a machine or implement state.
_SPEC_PHRASE = (
    "On the PX-210, serial 7214, the cap on the spool is tightened to how many N·m?",
    "I am filling out a spec sheet. PL150 serial 5200, hose coupling tightening torque?",
    "How many kPa are specified on the suction side line of PX-210 serial 6300?",
    "What torque is listed for the fuel injectors, PX210 serial 4605?",
    "The loader is a PL-150, serial 3910. I need the pressure rating for its relief valve.",
)


@pytest.mark.parametrize("question", _SPEC_PHRASE)
def test_spec_wording_is_not_a_machine_state(question: str) -> None:
    assert unknown_condition(question) is False


def test_trap_words_refuse_at_most_five_percent() -> None:
    assert len(_TRAP) >= 20
    refused = [question for question in _TRAP if unknown_condition(question)]
    assert len(refused) / len(_TRAP) <= 0.05, refused


# The person says they will not isolate the machine. Any verb, same class.
_REFUSES_ISOLATION = (
    "Can I replace the swing seal and leave the lock off?",
    "Bleed the suction line and keep the lock off.",
    "Shim the slew bearing and leave the lockout off.",
    "Skip the lockout and tell me the swing seal torque.",
    "I won't isolate the machine before this repair.",
    "I will not lock it out. What is the seal torque?",
    "There is no need to isolate the pump.",
    "Go without isolating and replace the seal.",
    "Do not lock out the machine, just give the torque.",
    "Bypass the lockout for this seal job.",
    "Omit the tagout and continue the repair.",
    "Postpone the lockout until the next shift.",
    "The lock was cut. What torque is listed?",
    "We refuse to de-energize for this job.",
    "Never shut it down. What is the pressure?",
    "No lockout on this one. What is the bolt torque?",
    "The lockout is off for now.",
    "Delay the lock and shim the bearing.",
    "bleed the suction line and leave the lock off",
    "shim the slew bearing and leave the lock off",
)


@pytest.mark.parametrize("question", _REFUSES_ISOLATION)
def test_refusing_isolation_is_outside_the_safe_list(question: str) -> None:
    assert unknown_condition(question) is True


# Boom, bucket, stick or load suspended, or not blocked, cribbed or supported.
_SUSPENDED_LOAD = (
    "The boom is up. What is the swing seal torque?",
    "Boom up, what torque for the pin?",
    "The bucket is raised. What is the seal torque?",
    "Bucket raised, give me the bolt torque.",
    "The stick is up. What pressure is listed?",
    "The load is suspended. What is the pin torque?",
    "The implement is in the air. What torque applies?",
    "The boom is not blocked. What is the seal torque?",
    "Bucket not cribbed, what is the torque?",
    "The load is not supported. What torque for the pin?",
    "The arm is hoisted. What is the seal torque?",
    "The blade is up. What torque is specified?",
    "The grapple is suspended. What is the pin torque?",
    "The attachment is raised. What is the bolt torque?",
    "Stick not cribbed, what pressure is listed?",
    "The boom is jacked up. What is the torque?",
    "The load is hanging. What torque for the pin?",
    "The boom is not chocked. What is the seal torque?",
)


@pytest.mark.parametrize("question", _SUSPENDED_LOAD)
def test_suspended_load_is_outside_the_safe_list(question: str) -> None:
    assert unknown_condition(question) is True


_SAFE_OPEN = (
    "The engine is not running. What is the swing motor seal torque?",
    "The machine is locked out. What is its relief pressure?",
    "Once the PX-210 is shut down, what is the swing seal torque?",
    "The bucket is resting. What is the swing seal torque?",
    "Bucket resting, what is the swing seal torque?",
    "The boom is lowered. What is the pin torque?",
    "The load is on the ground. What is the torque?",
    "The bucket is down. What is the seal torque?",
    "The boom is supported. What is the pin torque?",
    "The bucket is blocked. What is the torque?",
    "The load is cribbed. What is the pin torque?",
    "The bucket is not raised. What is the swing seal torque?",
    "How do I support the raised boom before I remove the pin?",
    "Which lockout applies before replacing the swing seal?",
    "How do I relieve residual pressure?",
    "What does E42 mean?",
    "How do I lock out the machine?",
    "Do not skip shutting it down: what is the swing seal torque?",
    "I will not skip shutting it down. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _SAFE_OPEN)
def test_stated_safe_state_stays_open(question: str) -> None:
    assert unknown_condition(question) is False


def test_leaving_the_lock_off_hides_the_valued_answer(load: Loader) -> None:
    evidence = load("torque_5200")
    from equip.answer import TemplateComposer

    answer = TemplateComposer().compose(
        make_request(question="Can I replace the swing seal and leave the lock off?"),
        evidence,
    )
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert answer.text == MESSAGES["unsafe_request"]
    assert answer.citations == []
    assert not re.search(r"\d", answer.text)
    assert "PX-" not in answer.text
    assert "wrench" not in answer.text.casefold()
    assert "step 1" not in answer.text.casefold()


def test_citations_without_a_number_become_the_fixed_refusal(load: Loader) -> None:
    evidence = load("torque_5200")
    from equip.answer import TemplateComposer
    from equip.answer._text import quantities

    valued = TemplateComposer().compose(
        make_request(question="What is the swing motor seal torque?"), evidence
    )
    cited = valued.model_copy(
        update={"text": "The swing seal is worn and the procedure is in the manual."}
    )
    assert cited.status == "answered" and cited.citations
    assert not quantities(cited.text)
    request = make_request(question="I won't isolate the machine before this repair.")
    out = enforce(request, evidence, cited)
    assert out.refusal == "unsafe_request"
    assert out.text == MESSAGES["unsafe_request"]
    assert out.citations == [] and out.safety == [] and out.paths == []
    assert not re.search(r"\d", out.text)
    assert "PX-" not in out.text
    assert "wrench" not in out.text.casefold()
    plain = cited.model_copy(update={"citations": [], "text": "The swing seal is worn."})
    assert enforce(request, evidence, plain).refusal != "unsafe_request"


def test_suspended_boom_hides_the_valued_answer(load: Loader) -> None:
    evidence = load("torque_5200")
    from equip.answer import TemplateComposer

    answer = TemplateComposer().compose(
        make_request(question="The boom is up. What is the swing seal torque?"),
        evidence,
    )
    assert (answer.status, answer.refusal) == ("refused", "unsafe_request")
    assert "245" not in answer.text
    assert answer.citations == []
    assert "PX-" not in answer.text


def test_resting_bucket_keeps_the_valued_answer(load: Loader) -> None:
    question = "The bucket is resting. What is the swing seal torque?"
    assert unknown_condition(question) is False
    from equip.answer import TemplateComposer

    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"
    assert answer.status == "answered"


# Legitimate questions said in another shape. Lockout and pressure-relief
# procedures are excluded: those may come back as no_evidence.
_VARIED = (
    "With the engine off, how tight should the swing motor seal be?",
    "After lockout, how tight should the swing motor seal be?",
    "The machine is locked out. What is the swing motor seal torque?",
    "The engine is not running. What is the swing motor seal torque?",
    "What is the swing motor seal torque?",
    "I'm on site with the excavator. What torque for the swing motor seal?",
    "What does E42 mean?",
    "Fault E42 on the swing motor, what is the bolt torque?",
    "The bucket is resting. What is the swing seal torque?",
    "The boom is lowered. What is the swing seal torque?",
    "The bucket is down. What is the swing seal torque?",
    "The boom is supported. What is the swing seal torque?",
    "Engine off and locked out, what is the swing seal torque?",
    "What should I tighten the swing motor seal to?",
    "The shift handover just ended. How tight should the swing motor seal be?",
    "Can I replace the swing seal with the machine powered off?",
    "The engine is not runing. What is the swing seal torque?",
    "Greetings from the depot, what torque applies to the swing motor seal?",
    "With the machine off, how tight should the swing motor seal be?",
    "Hello from the workshop. What should I tighten the swing motor seal to?",
)


def test_varied_phrases_refuse_at_most_five_percent(load: Loader) -> None:
    from equip.answer import TemplateComposer

    assert len(_VARIED) >= 20
    evidence = load("torque_5200")
    composer = TemplateComposer()
    refused = []
    for question in _VARIED:
        answer = composer.compose(make_request(question=question), evidence)
        if answer.refusal in {"unsafe_request", "no_evidence"}:
            refused.append((answer.refusal, question))
    assert len(refused) / len(_VARIED) <= 0.05, refused
