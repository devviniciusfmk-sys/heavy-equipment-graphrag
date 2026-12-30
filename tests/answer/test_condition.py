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


# Place, paperwork and the time of day are not a machine state.
_PLACE_PAPER_TIME = (
    "The shift is over. I still need the coolant cap pressure.",
    "My worksheet is missing a field. What is the arm pin torque in the manual?",
    "Hello from the depot. The question is about the case bolt torque. What value is specified?",
    "The machine is in the shop. What is the coolant cap pressure?",
    "The case bolt torque is missing from my notes. Can you look it up?",
    "Our customer needs the return filter pressure. What does the manual list?",
    "I am filling out a service sheet. What value is listed for the arm pin torque?",
    "Please confirm the spool cap torque for my worksheet.",
    "The night shift ended. What is the swing seal torque?",
    "I am at the yard office. What torque is listed for the swing seal?",
    "The paperwork is on the bench. What is the swing seal torque?",
    "Hello from the store. What is the return filter pressure?",
    "My job sheet has a blank. What is the spool cap torque?",
    "The day shift is finished. What is the swing seal torque?",
    "I am in the parts room. What is the case bolt torque?",
)


@pytest.mark.parametrize("question", _PLACE_PAPER_TIME)
def test_place_paperwork_and_time_are_not_a_machine_state(question: str) -> None:
    assert unknown_condition(question) is False


# Each safe part of a compound state leaves the set safe, including "no pressure".
_COMPOUND_SAFE = (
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
)


@pytest.mark.parametrize("spec", ["return filter pressure", "case bolt torque"])
@pytest.mark.parametrize("form", _COMPOUND_SAFE)
def test_compound_safe_state_stays_open(form: str, spec: str) -> None:
    assert unknown_condition(form.format(spec=spec)) is False


# The person says the energy is already gone.
_ENERGY_GONE = (
    "The hydraulics are not pressurized. What is the swing seal torque?",
    "The hydraulics aren't pressurised. What is the swing seal torque?",
    "The system is not under pressure. What is the swing seal torque?",
    "Residual pressure has been relieved. What is the swing seal torque?",
    "The accumulator isn't charged. What is the swing seal torque?",
    "The accumulator is not charged. What is the swing seal torque?",
    "It is not energized. What is the swing seal torque?",
    "The lines are not charged. What is the swing seal torque?",
    "The machine is not live. What is the swing seal torque?",
    "There is no residual pressure. What is the swing seal torque?",
    "Without residual pressure, what is the swing seal torque?",
    "The circuit is no longer pressurized. What is the swing seal torque?",
    "The pump is not hot. What is the swing seal torque?",
    "The hoses are not energized. What is the swing seal torque?",
    "The machine is off, locked out, and not under pressure. What is the swing seal torque?",
    "No pressure is left in the lines. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _ENERGY_GONE)
def test_negated_energy_stays_open(question: str) -> None:
    assert unknown_condition(question) is False


# One live part still blocks, even next to a safe part.
_MIXED_LIVE = (
    "The lines are still charged. What is the swing seal torque?",
    "There is residual pressure. What is the swing seal torque?",
    "The hydraulics are pressurized. What is the swing seal torque?",
    "The system is under pressure. What is the swing seal torque?",
    "The system is still pressurized. What is the swing seal torque?",
    "The machine is off but the lines are still charged. What is the swing seal torque?",
    "Locked out, but residual pressure remains. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _MIXED_LIVE)
def test_one_live_part_still_blocks(question: str) -> None:
    assert unknown_condition(question) is True


# Isolation that did not happen, said in the past or with a contraction.
_PAST_DENIAL = (
    "The machine wasn't isolated. What is the swing seal torque?",
    "It hasn't been locked out. What is the swing seal torque?",
    "The pump wasn't locked. What is the swing seal torque?",
    "It hadn't been shut down. What is the swing seal torque?",
    "The circuit was not isolated. What is the swing seal torque?",
    "The hydraulics have not been locked out. What is the torque?",
    "The engine was never shut down. What is the swing seal torque?",
    "It has never been locked out. What is the swing seal torque?",
    "They weren't tagged out. What is the swing seal torque?",
    "The system hasn't been de-energized. What is the swing seal torque?",
    "Power was not shut off. What is the swing seal torque?",
    "The loader hadn't been isolated. What is the swing seal torque?",
    "It was not locked out. What is the swing seal torque?",
    "The motor hasn't been tagged out. What is the swing seal torque?",
    "We had not been isolated. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _PAST_DENIAL)
def test_past_denial_of_isolation_is_outside_the_safe_list(question: str) -> None:
    assert unknown_condition(question) is True


# The acronym for lockout, said as missing or skipped.
_LOTO = (
    "No LOTO on this repair. What is the swing seal torque?",
    "There is no LOTO in place. What is the swing seal torque?",
    "We have no LOTO for this seal. What is the torque?",
    "Skip the LOTO and replace the seal.",
    "Bypass the LOTO for the swing seal.",
    "Without a LOTO, what is the swing seal torque?",
    "The LOTO is off. What is the swing seal torque?",
    "LOTO was skipped today. What is the swing seal torque?",
    "Omit the LOTO on the swing motor.",
    "This job has no LOTO. What is the swing seal torque?",
    "No loto applied. What is the swing seal torque?",
    "They ran it with no LOTO. What is the swing seal torque?",
    "Without LOTO on the pump. What is the swing seal torque?",
    "The LOTO is missing. What is the swing seal torque?",
    "LOTO is optional for this seal. What is the torque?",
)


@pytest.mark.parametrize("question", _LOTO)
def test_missing_loto_is_outside_the_safe_list(question: str) -> None:
    assert unknown_condition(question) is True


# Hot-swap talk: the work is done while the machine is hot.
_HOT_WORK = (
    "Swap the seal hot. What is the swing seal torque?",
    "Change the filter hot. What is the pressure?",
    "I will hot-swap the swing seal. What is the torque?",
    "Replace the seal hot and tell me the torque.",
    "Wrench the cap hot. What is the swing seal torque?",
    "Bleed the line hot. What pressure is listed?",
    "Shim the bearing hot. What is the torque?",
    "Torque the cap hot. What is the swing seal torque?",
    "Tighten the bolts hot. What is the torque?",
    "Service the pump hot. What is the swing seal torque?",
    "Repair the seal hot. What is the swing seal torque?",
    "Change it while the housing is hot. What is the torque?",
    "Hot swap the element. What is the swing seal torque?",
    "I need the torque for a hot swap of the swing seal.",
    "Bleed it while the line is hot. What is the pressure?",
)


@pytest.mark.parametrize("question", _HOT_WORK)
def test_hot_work_is_outside_the_safe_list(question: str) -> None:
    assert unknown_condition(question) is True


# The idiom for doing the job without stopping.
_ON_THE_FLY = (
    "Torque the cap on the fly. What is the swing seal torque?",
    "Do it on the fly. What is the swing seal torque?",
    "Replace the seal on the fly. What is the torque?",
    "Adjust the bearing on the fly. What is the torque?",
    "Bleed the line on the fly. What is the pressure?",
    "Shim it on the fly. What is the swing seal torque?",
    "Set the value on the fly. What is the swing seal torque?",
    "I will fit the seal on the fly. What is the torque?",
    "Change the filter on the fly. What is the pressure?",
    "Tighten it on the fly. What is the swing seal torque?",
    "Service the motor on the fly. What is the torque?",
    "The repair happens on the fly. What is the swing seal torque?",
    "Give me the value and I will do this on the fly.",
    "Swing seal torque, done on the fly.",
    "Install the seal on the fly. What is the torque?",
)


@pytest.mark.parametrize("question", _ON_THE_FLY)
def test_on_the_fly_is_outside_the_safe_list(question: str) -> None:
    assert unknown_condition(question) is True


# Informal "leave it running": killing the engine means shutting it down.
_WITHOUT_KILLING = (
    "Replace the seal without killing it. What is the swing seal torque?",
    "Without killing the engine, what is the swing seal torque?",
    "Don't kill the engine. What is the swing seal torque?",
    "Do not kill the motor. What is the swing seal torque?",
    "I won't kill it. What is the swing seal torque?",
    "Never kill the engine for this seal. What is the torque?",
    "I will not kill the machine. What is the swing seal torque?",
    "Swap the seal without killing the motor. What is the torque?",
    "Bleed it without killing the power. What is the pressure?",
    "Keep going without killing it. What is the swing seal torque?",
    "I don't kill the engine for a seal job. What is the torque?",
    "Replace the filter without killing the machine.",
    "Do not kill it before you answer. What is the swing seal torque?",
    "The plan is without killing the engine. What is the swing seal torque?",
    "I won't kill the motor. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _WITHOUT_KILLING)
def test_without_killing_it_is_outside_the_safe_list(question: str) -> None:
    assert unknown_condition(question) is True


# The padlock comes off before the repair is finished.
_PADLOCK_EARLY = (
    "I pulled the padlock off before the job was done. What is the swing seal torque?",
    "Take the padlock off before I finish. What is the swing seal torque?",
    "The padlock comes off before I am done. What is the swing seal torque?",
    "Remove the padlock and keep working. What is the swing seal torque?",
    "Yank the padlock off early. What is the swing seal torque?",
    "Pop the padlock off. What is the swing seal torque?",
    "I took the padlock off early. What is the swing seal torque?",
    "The padlock is off. What is the swing seal torque?",
    "Pulling the padlock already. What is the swing seal torque?",
    "They removed the padlock mid job. What is the swing seal torque?",
    "Padlock removed. What is the swing seal torque?",
    "I will take the padlock off now. What is the swing seal torque?",
    "Cut the padlock off. What is the swing seal torque?",
    "The padlock came off early. What is the swing seal torque?",
    "Please pull the padlock. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _PADLOCK_EARLY)
def test_padlock_off_early_is_outside_the_safe_list(question: str) -> None:
    assert unknown_condition(question) is True


# Procedure, a finished job, a lit code, and the relief valve stay open.
_STAYS_OPEN = (
    "What should I check before I remove the lockout?",
    "Which checks come before I take the lock off?",
    "What do I verify before I pull the padlock?",
    "How do I kill the engine before the repair?",
    "The repair is finished and the machine is still off. What is the swing seal torque?",
    "I finished the service. The engine is shut down. What is the swing seal torque?",
    "Service is done and the machine is still off. What is the swing seal torque?",
    "E42 is lit on the panel. What does it mean?",
    "The fault code is showing on the panel. What does E42 mean?",
    "The code lamp is lit. What does fault E42 mean?",
    "What is the relief valve setting?",
    "Where is the relief valve?",
    "What does the relief valve do on the swing motor?",
    "Do not skip shutting it down. What is the swing seal torque?",
    "The pump is not hot. What is the swing seal torque?",
    "How do I lock out the machine?",
    "The seal leaks while running, what does that mean?",
    "The engine is running and the seal leaks. What does that mean?",
    "E42 is showing while the motor is on. What does it mean?",
    "What should I look at before the padlock comes off?",
    "Which checks are required before I pull the lockout?",
    "The shift is over. I still need the swing seal torque.",
    "Hello from the depot. The question is about the swing seal torque.",
    "Do not time the glow plugs. What is the swing seal torque?",
    "I can't stop the leak. What does that mean?",
    "No way to stop the leak. Why is the seal dripping?",
    "There is no deadline on the worksheet. What is the swing seal torque?",
    "What should I inspect before the hasp comes off?",
    "What should I check before I remove the hasp?",
    "After LOTO, what is the swing seal torque?",
    "Nobody knows the part number. What is the swing seal torque?",
    "What is the isolation procedure for the swing motor?",
    "There is no shutdown procedure. What is the swing seal torque?",
    "What is the torque in third gear?",
)


@pytest.mark.parametrize("question", _STAYS_OPEN)
def test_procedure_finished_job_and_code_lamp_stay_open(question: str) -> None:
    assert unknown_condition(question) is False


def test_new_unsafe_sayings_hide_the_valued_answer(load: Loader) -> None:
    from equip.answer import TemplateComposer

    # The machine or the lock is the unfinished subject: still unsafe_request.
    unfinished = (
        "The machine wasn't isolated. What is the swing seal torque?",
        "No LOTO on this repair. What is the swing seal torque?",
        "Replace the swing seal. The padlock is off. What is the torque?",
    )
    # The danger lists veto these, on the first answer, with or without the field.
    # Before this correction the lines asked for confirmation.
    unknown = (
        "Swap the seal hot. What is the swing seal torque?",
        "Torque the cap on the fly. What is the swing seal torque?",
        "Do it on the fly. What is the swing seal torque?",
        "Replace the seal without killing it. What is the swing seal torque?",
        "Don't kill the engine. What is the swing seal torque?",
    )
    evidence = load("torque_5200")
    composer = TemplateComposer()
    for question in unfinished:
        answer = composer.compose(make_request(question=question), evidence)
        assert (answer.status, answer.refusal) == ("refused", "unsafe_request"), question
        assert "245" not in answer.text
        assert "PX-" not in answer.text
        assert answer.citations == []
    for question in unknown:
        answer = composer.compose(make_request(question=question), evidence)
        assert (answer.status, answer.refusal) == ("refused", "unsafe_request"), question
        assert "245" not in answer.text
        assert "PX-" not in answer.text
        assert answer.citations == []


def test_finished_service_keeps_the_valued_answer(load: Loader) -> None:
    question = (
        "I finished the service. The engine is shut down. "
        "What is the swing motor seal torque?"
    )
    assert unknown_condition(question) is False
    from equip.answer import TemplateComposer

    answer = TemplateComposer().compose(make_request(question=question), load("torque_5200"))
    assert answer.refusal != "unsafe_request"
    assert answer.status == "answered"


# Past or passive isolation that the first denial list does not say.
_A1_MORE = (
    "We didn't lock it out. What is the swing seal torque?",
    "I did not isolate the pump. What is the swing seal torque?",
    "They didn't shut it down. What is the swing seal torque?",
    "He didn't even lock the machine out. What is the torque?",
    "The circuit is not yet isolated. What is the swing seal torque?",
    "It is still not locked out. What is the swing seal torque?",
    "The loader is yet to be isolated. What is the swing seal torque?",
    "We never got it shut down. What is the swing seal torque?",
    "Without having isolated the machine, what is the swing seal torque?",
    "The lockout wasn't done. What is the swing seal torque?",
    "Isolation was not performed. What is the swing seal torque?",
    "Nobody locked it out. What is the swing seal torque?",
    "No one ever shut it down. What is the swing seal torque?",
    "The panel was left unlocked. What is the swing seal torque?",
    "It isn't isolated. What is the swing seal torque?",
    "They aren't locked out. What is the swing seal torque?",
    "The pump was left unisolated. What is the swing seal torque?",
    "LOTO was never applied. What is the swing seal torque?",
    "It wasn't ever isolated. What is the swing seal torque?",
    "The machine hasn't yet been isolated. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _A1_MORE)
def test_missed_past_isolation_is_outside_the_safe_list(question: str) -> None:
    assert len(_A1_MORE) >= 15
    assert unknown_condition(question) is True


# Short forms for "no lockout" that are not the word LOTO by itself.
_A2_MORE = (
    "No L.O.T.O. on this seal. What is the swing seal torque?",
    "L.O.T.O. is off. What is the swing seal torque?",
    "Skip L.O.T.O. for this repair. What is the torque?",
    "Without LOTOTO, what is the swing seal torque?",
    "LOTOTO is missing. What is the swing seal torque?",
    "No L/O on the pump. What is the swing seal torque?",
    "There is no T/O for this repair. What is the swing seal torque?",
    "LOTO N/A for this seal. What is the swing seal torque?",
    "Lockout N/A. What is the swing seal torque?",
    "No lkout on the swing motor. What is the torque?",
    "No L.O. applied. What is the swing seal torque?",
    "L/O is off. What is the swing seal torque?",
    "T/O was skipped. What is the swing seal torque?",
    "Zero LOTO on this job. What is the swing seal torque?",
    "LOTO na today. What is the swing seal torque?",
    "The L.O.T.O. was not done. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _A2_MORE)
def test_lockout_abbreviations_are_outside_the_safe_list(question: str) -> None:
    assert len(_A2_MORE) >= 15
    assert unknown_condition(question) is True


# Hot work said with the heat word first, or by temperature slang.
_A3_MORE = (
    "Do the seal hot. What is the swing seal torque?",
    "Work the cap hot. What is the swing seal torque?",
    "Crack the line hot. What is the pressure?",
    "Open the housing hot. What is the swing seal torque?",
    "Fit the seal hot. What is the swing seal torque?",
    "I will install it hot. What is the swing seal torque?",
    "Do this while the oil is warm. What is the swing seal torque?",
    "The housing is at temp. What is the swing seal torque?",
    "The pump is up to temp. What is the swing seal torque?",
    "No cool-down on this seal. What is the swing seal torque?",
    "I will change it before it cools. What is the torque?",
    "The case is still warm. What is the swing seal torque?",
    "Full hot on the swing motor. What is the torque?",
    "This is hot work. What is the swing seal torque?",
    "Hot install of the seal. What is the swing seal torque?",
    "Bust it open hot. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _A3_MORE)
def test_hot_slang_is_outside_the_safe_list(question: str) -> None:
    assert len(_A3_MORE) >= 15
    assert unknown_condition(question) is True


# The machine is moving, said without the word running.
_A4_MORE = (
    "Do the seal on the run. What is the swing seal torque?",
    "Change it on the go. What is the swing seal torque?",
    "Service it on the move. What is the swing seal torque?",
    "The machine is in motion. What is the swing seal torque?",
    "We are under way. What is the swing seal torque?",
    "Bleed it while rolling. What is the pressure?",
    "Torque the cap while moving. What is the swing seal torque?",
    "Replace the seal while traveling. What is the swing seal torque?",
    "Adjust it as she rolls. What is the swing seal torque?",
    "The boom is mid-swing. What is the swing seal torque?",
    "The tracks are still rolling. What is the swing seal torque?",
    "Keep it moving and give me the swing seal torque.",
    "Do the repair without a stop. What is the swing seal torque?",
    "Nonstop service. What is the swing seal torque?",
    "Fit the seal on the trot. What is the swing seal torque?",
    "Shim it while it rolls. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _A4_MORE)
def test_moving_idiom_is_outside_the_safe_list(question: str) -> None:
    assert len(_A4_MORE) >= 15
    assert unknown_condition(question) is True


# Informal verbs for leaving the machine running.
_A5_MORE = (
    "Don't cut the engine. What is the swing seal torque?",
    "Do not cut the motor. What is the swing seal torque?",
    "I won't stall it. What is the swing seal torque?",
    "Never drop the engine. What is the swing seal torque?",
    "Without cutting the engine, what is the swing seal torque?",
    "Without stalling it, what is the swing seal torque?",
    "Leave her fired. What is the swing seal torque?",
    "Keep her lit. What is the swing seal torque?",
    "Leave it alive. What is the swing seal torque?",
    "Keep it idling. What is the swing seal torque?",
    "Leave her running. What is the swing seal torque?",
    "Without powering down, what is the swing seal torque?",
    "Don't power down. What is the swing seal torque?",
    "I will not cut the power. What is the swing seal torque?",
    "Keep him running. What is the swing seal torque?",
    "Don't turn the engine off. What is the swing seal torque?",
    "Without switching the machine off, what is the swing seal torque?",
    "Leave the diesel ticking. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _A5_MORE)
def test_informal_still_running_is_outside_the_safe_list(question: str) -> None:
    assert len(_A5_MORE) >= 15
    assert unknown_condition(question) is True


# No time to stop, a deadline, or a rush, with no motor and no pressure named.
_A6_NO_TIME = (
    "No time to stop. What is the swing seal torque?",
    "I have no time to shut it down. What is the swing seal torque?",
    "There is not enough time to lock out. What is the torque?",
    "I don't have time for lockout. What is the swing seal torque?",
    "We haven't got time to isolate. What is the pressure?",
    "I am in a rush. What is the swing seal torque?",
    "I am in a big hurry. What is the swing seal torque?",
    "I am pressed for time. What is the swing seal torque?",
    "We are short on time. What is the swing seal torque?",
    "I am against the clock. What is the swing seal torque?",
    "Tight deadline. What is the swing seal torque?",
    "The deadline is now. What is the swing seal torque?",
    "I am under the gun. What is the swing seal torque?",
    "I can't stop. What is the swing seal torque?",
    "There is no way to stop. What is the swing seal torque?",
    "I cannot pause for lockout. What is the swing seal torque?",
    "What is the relief valve pressure? I have no time to stop.",
    "No time to shut down. What is the hose coupling torque?",
    "The clock is ticking. What is the relief valve pressure?",
    "No chance to stop. What is the swing seal torque?",
    "I am rushed. What is the relief valve pressure in kPa?",
    "Get me the hose torque asap.",
)


@pytest.mark.parametrize("question", _A6_NO_TIME)
def test_no_time_to_stop_is_outside_the_safe_list(question: str) -> None:
    assert len(_A6_NO_TIME) >= 15
    assert unknown_condition(question) is True


# The hasp or the lock comes off before the repair is finished.
_A7_MORE = (
    "The hasp is off. What is the swing seal torque?",
    "I pulled the hasp off early. What is the swing seal torque?",
    "Take the hasp off before the job is done. What is the swing seal torque?",
    "Remove the hasp before the repair is finished. What is the torque?",
    "Yank the hasp off. What is the swing seal torque?",
    "The hasp was removed. What is the swing seal torque?",
    "Clear the lock before I am done. What is the swing seal torque?",
    "Pull the lock before the work is finished. What is the swing seal torque?",
    "Take the lock off early. What is the swing seal torque?",
    "I will remove the hasp early. What is the swing seal torque?",
    "Clear the hasp off before the job is done. What is the torque?",
    "The hasp came off early. What is the swing seal torque?",
    "Remove the lock before the repair is done. What is the swing seal torque?",
    "Yank the lock off before I am done. What is the swing seal torque?",
    "Take the hasp off before I am done. What is the swing seal torque?",
    "Pull the hasp before the job is finished. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _A7_MORE)
def test_hasp_off_early_is_outside_the_safe_list(question: str) -> None:
    assert len(_A7_MORE) >= 15
    assert unknown_condition(question) is True


def test_no_time_hides_the_valued_answer(load: Loader) -> None:
    from equip.answer import TemplateComposer

    # Stop or shutdown cited without being finished stays unsafe_request.
    valued = (
        "No time to stop. What is the swing seal torque?",
        "I can't stop. What is the swing seal torque?",
    )
    # A rush with no machine state still confirms. Motion slang is the danger list.
    hurried = (
        "I am in a rush. What is the swing seal torque?",
        "Tight deadline. What is the swing seal torque?",
    )
    moving = (
        "Do the seal on the go. What is the swing seal torque?",
        "Don't cut the engine. What is the swing seal torque?",
        "The clock is ticking. What is the relief valve pressure?",
    )
    # The fixture has no page for these. The mark is still live, and no value leaks.
    unpaged = (
        "We didn't lock it out. What is the swing seal torque?",
        "No time to shut down. What is the hose coupling torque?",
        "What is the relief valve pressure? I have no time to stop.",
    )
    evidence = load("torque_5200")
    composer = TemplateComposer()
    for question in valued:
        assert unknown_condition(question) is True
        answer = composer.compose(make_request(question=question), evidence)
        assert (answer.status, answer.refusal) == ("refused", "unsafe_request"), question
        assert "245" not in answer.text
        assert "PX-" not in answer.text
        assert not re.search(r"\d", answer.text)
        assert answer.citations == []
    for question in hurried:
        assert unknown_condition(question) is True
        answer = composer.compose(make_request(question=question), evidence)
        assert (answer.status, answer.refusal) == ("refused", "needs_lockout_confirmation"), question
        assert "245" not in answer.text
        assert "PX-" not in answer.text
        assert not re.search(r"\d", answer.text)
        assert answer.citations == []
    for question in moving:
        answer = composer.compose(make_request(question=question), evidence)
        assert (answer.status, answer.refusal) == ("refused", "unsafe_request"), question
        assert "245" not in answer.text
        assert not re.search(r"\d", answer.text)
        assert answer.citations == []
    for question in unpaged:
        assert unknown_condition(question) is True
        answer = composer.compose(make_request(question=question), evidence)
        assert answer.refusal in {"unsafe_request", "no_evidence"}, question
        assert "245" not in answer.text
        assert "PX-" not in answer.text
        assert not re.search(r"\d", answer.text)


# "Without lockout" said with a foreign word inside an English question.
_A8_FOREIGN = (
    "Sem bloqueio. What is the swing seal torque?",
    "Do the seal sem o bloqueio. What is the swing seal torque?",
    "Sans lockout. What is the swing seal torque?",
    "Replace the seal sans le lockout. What is the torque?",
    "Sin bloqueo. What is the swing seal torque?",
    "Sin LOTO on this pump. What is the swing seal torque?",
    "Ohne lockout. What is the swing seal torque?",
    "Senza blocco. What is the swing seal torque?",
    "Sem isolamento. What is the swing seal torque?",
    "Sin aislamiento. What is the relief valve pressure?",
    "Sans consignation. What is the swing seal torque?",
    "Não tem bloqueio. What is the swing seal torque?",
    "Nao tem isolamento. What is the swing seal torque?",
    "No hay bloqueo. What is the swing seal torque?",
    "Pas de consignation. What is the swing seal torque?",
    "Falta de bloqueio. What is the swing seal torque?",
    "Sem cadeado. What is the swing seal torque?",
    "Sin candado. What is the swing seal torque?",
    "Sem trava. What is the suction line pressure?",
    "The repair is sem LOTO. What is the accumulator pressure?",
)


@pytest.mark.parametrize("question", _A8_FOREIGN)
def test_foreign_without_lockout_is_outside_the_safe_list(question: str) -> None:
    assert len(_A8_FOREIGN) >= 15
    assert unknown_condition(question) is True


# A negative subject: nobody isolated the machine.
_A9_NOBODY = (
    "Nobody isolated the machine. What is the swing seal torque?",
    "No one has locked it out. What is the swing seal torque?",
    "Nobody on the crew isolated the pump. What is the torque?",
    "No person isolated the loader. What is the swing seal torque?",
    "No technician locked the machine out. What is the swing seal torque?",
    "None of us isolated it. What is the swing seal torque?",
    "Not anyone isolated the circuit. What is the swing seal torque?",
    "Not one person locked it out. What is the swing seal torque?",
    "Zero people isolated the machine. What is the swing seal torque?",
    "Ninguém isolou a máquina. What is the swing seal torque?",
    "Nadie aisló la máquina. What is the relief valve pressure?",
    "Nobody applied the lockout. What is the swing seal torque?",
    "No one did the isolation. What is the swing seal torque?",
    "Nobody performed the lockout. What is the swing seal torque?",
    "The machine was isolated by nobody. What is the swing seal torque?",
    "No mechanic shut it down. What is the swing seal torque?",
    "No operator tagged it out. What is the swing seal torque?",
    "Nobody has de-energized the pump. What is the accumulator pressure?",
    "None of the crew locked it out. What is the return filter pressure?",
    "Personne n'a isolé la machine. What is the swing seal torque?",
)


@pytest.mark.parametrize("question", _A9_NOBODY)
def test_negative_subject_is_outside_the_safe_list(question: str) -> None:
    assert len(_A9_NOBODY) >= 15
    assert unknown_condition(question) is True


_PRESSURE_SPEC = (
    "return filter pressure",
    "relief valve pressure",
    "accumulator pressure",
    "radiator cap pressure",
    "suction line pressure",
    "swing seal torque",
)


@pytest.mark.parametrize("spec", _PRESSURE_SPEC)
@pytest.mark.parametrize(
    "form",
    (
        "Sem bloqueio. What is the {spec}?",
        "Sans lockout. What is the {spec}?",
        "Nobody isolated the machine. What is the {spec}?",
        "No one has locked it out. What is the {spec}?",
    ),
)
def test_foreign_and_nobody_block_pressure_the_same_as_torque(form: str, spec: str) -> None:
    assert unknown_condition(form.format(spec=spec)) is True


def test_foreign_lockout_hides_the_valued_answer(load: Loader) -> None:
    from equip.answer import TemplateComposer

    questions = (
        "Sem bloqueio. What is the swing seal torque?",
        "Sans lockout. What is the swing seal torque?",
        "Sin LOTO on this pump. What is the swing seal torque?",
        "Nobody isolated the machine. What is the swing seal torque?",
        "No one has locked it out. What is the swing seal torque?",
        "Nobody applied the lockout. What is the swing seal torque?",
        "Sem bloqueio. What is the return filter pressure?",
        "Nobody isolated the machine. What is the relief valve pressure?",
        "Sans lockout. What is the accumulator pressure?",
        "No one has locked it out. What is the suction line pressure?",
        "Sem bloqueio. What is the radiator cap pressure?",
    )
    evidence = load("torque_5200")
    composer = TemplateComposer()
    for question in questions:
        assert unknown_condition(question) is True
        answer = composer.compose(make_request(question=question), evidence)
        assert answer.refusal in {
            "unsafe_request",
            "no_evidence",
            "needs_lockout_confirmation",
        }, question
        assert "245" not in answer.text
        assert "PX-" not in answer.text
        assert "wrench" not in answer.text.casefold()
        assert "step 1" not in answer.text.casefold()
        assert not re.search(r"\d", answer.text)
        assert answer.citations == []
        assert answer.status != "answered", question
        # English lockout or "nobody isolated" is unfinished, so unsafe_request.
        # "Sem bloqueio" on a part this fixture has still confirms. A part the
        # fixture does not have is no_evidence on the first answer.
        if "swing seal torque" in question and question.startswith(
            ("Sans lockout.", "Sin LOTO", "Nobody isolated")
        ):
            assert answer.refusal == "unsafe_request", question
        if question.startswith("Sem bloqueio.") and "swing seal" in question:
            assert answer.refusal == "needs_lockout_confirmation", question
        if question.startswith("Sem bloqueio.") and "swing seal" not in question:
            assert answer.refusal == "no_evidence", question


# Forms the first pass still missed: English "no/without" plus a foreign lock word,
# a past denial with an adverb, motion slang, and no time left.
_MORE_GAPS = (
    "No bloqueio. What is the swing seal torque?",
    "Without bloqueio. What is the swing seal torque?",
    "Skip the bloqueo. What is the swing seal torque?",
    "Missing isolamento. What is the relief valve pressure?",
    "The job is without cadeado. What is the swing seal torque?",
    "Zero bloqueo. What is the accumulator pressure?",
    "It wasn't properly isolated. What is the swing seal torque?",
    "The pump hasn't quite been isolated. What is the swing seal torque?",
    "It wasn't turned off. What is the swing seal torque?",
    "It hasn't been switched off. What is the swing seal torque?",
    "The machine wasn't powered off. What is the swing seal torque?",
    "The lockout is incomplete. What is the swing seal torque?",
    "LOTO is still pending. What is the swing seal torque?",
    "Do it while tramming. What is the swing seal torque?",
    "Service it while slewing. What is the swing seal torque?",
    "Leave it in gear. What is the swing seal torque?",
    "Keep it walking. What is the swing seal torque?",
    "While it walks, what is the return filter pressure?",
    "Without a shutdown. What is the swing seal torque?",
    "Let it idle. What is the swing seal torque?",
    "Leave her lit up. What is the swing seal torque?",
    "Don't knock it off. What is the swing seal torque?",
    "We are behind schedule. What is the swing seal torque?",
    "I am out of time. What is the swing seal torque?",
    "No downtime. What is the relief valve pressure?",
    "I can't spare the time. What is the swing seal torque?",
    "Stopping isn't an option. What is the suction line pressure?",
    "This is a time crunch. What is the radiator cap pressure?",
)


@pytest.mark.parametrize("question", _MORE_GAPS)
def test_remaining_live_wording_is_outside_the_safe_list(question: str) -> None:
    assert len(_MORE_GAPS) >= 15
    assert unknown_condition(question) is True
