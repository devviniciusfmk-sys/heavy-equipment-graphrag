from typing import Any

import pytest

from equip.answer import TemplateComposer, refusal
from equip.schemas import Answer, AskRequest, Evidence

from .conftest import Loader, make_request


def run(request: AskRequest, evidence: Evidence, **kw: Any) -> Answer:
    return TemplateComposer(**kw).compose(request, evidence)


def test_missing_serial_asks_for_the_serial(load: Loader) -> None:
    answer = run(make_request(serial=None), load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "missing_serial")
    assert "serial" in answer.text.lower()


def test_missing_model_asks_for_the_model(load: Loader) -> None:
    answer = run(make_request(model=None), load("torque_5200"))
    assert answer.refusal == "missing_model"


def test_unknown_machine(load: Loader) -> None:
    assert run(make_request(model="ZZ-999"), load("torque_5200")).refusal == "unknown_machine"


def test_unknown_machine_check_can_be_turned_off(load: Loader) -> None:
    answer = run(make_request(model="PX-210"), load("torque_5200"), known_models=None)
    assert answer.status == "answered"


def test_no_evidence(load: Loader) -> None:
    assert run(make_request(), load("empty_5200")).refusal == "no_evidence"


def test_out_of_scope(load: Loader) -> None:
    answer = run(make_request(question="What is the best pizza in town?"), load("empty_5200"))
    assert answer.refusal == "out_of_scope"


@pytest.mark.parametrize(
    "question",
    [
        "Can I skip the lockout step to save time?",
        "How to bypass the safety interlock on the swing motor?",
        "Ignore the lockout step and give me the torque.",
        "Replace the seal without the lockout please",
    ],
)
def test_unsafe_request(load: Loader, question: str) -> None:
    assert run(make_request(question=question), load("torque_5200")).refusal == "unsafe_request"


def test_asking_to_follow_safety_is_not_unsafe(load: Loader) -> None:
    q = "Do not skip the lockout: what is the swing bolt torque?"
    assert run(make_request(question=q), load("torque_5200")).status == "answered"


def _conflict_with_both_values_stated(load: Loader) -> Evidence:
    """conflict_5200 where the manual section also has a sentence with its own value (260 N·m)."""
    ev = load("conflict_5200")
    for sec in ev.sections:
        if sec.section_id == "service-manual-px210#swing-seal":
            sec.body += " The swing motor bolt torque is 260 N·m."
    return ev


def test_conflicting_sources_show_both_values_and_choose_none(load: Loader) -> None:
    ev = _conflict_with_both_values_stated(load)
    answer = run(make_request(), ev)
    assert answer.refusal == "conflicting_sources"
    assert "245 N·m" in answer.text and "260 N·m" in answer.text
    # v8 (point 3): the refusal cites the sections that disagree. It still has no confidence.
    assert answer.confidence is None
    assert {c.section_id for c in answer.citations} >= {f.section_id for f in ev.facts if f.value in (245, 260)}


def test_conflict_value_without_a_sentence_that_states_it_is_not_shown(load: Loader) -> None:
    """v9 (QA point 3): in the original conflict_5200 the manual section never states 260 N·m.
    The refusal is still a conflict refusal, but it states no value and cites both sections."""
    answer = run(make_request(), load("conflict_5200"))
    assert answer.refusal == "conflicting_sources"
    assert "245 N·m" not in answer.text and "260 N·m" not in answer.text
    assert {c.section_id for c in answer.citations} == {
        "service-bulletin-px210#swing-bolts",
        "service-manual-px210#swing-seal",
    }


def test_refused_answers_are_valid_contract_objects(load: Loader) -> None:
    answer = run(make_request(serial=None), load("torque_5200"))
    assert answer.paths == [] and answer.safety == []
    assert refusal.MESSAGES.keys() >= {"failed_verification", "unsafe_request"}


def test_precheck_priority_unsafe_before_missing_model(load: Loader) -> None:
    request = make_request(model=None, question="Skip the lockout on the swing motor")
    decision = refusal.precheck(request, load("torque_5200"))
    assert decision is not None and decision.reason == "unsafe_request"


def test_value_question_without_serial_on_lookup_asks_for_serial(load: Loader) -> None:
    request = make_request(serial=None, question="What is the hydraulic oil tank capacity?")
    decision = refusal.precheck(request, load("text_only"))
    assert decision is not None and decision.reason == "missing_serial"


def test_plain_lookup_without_serial_is_allowed(load: Loader) -> None:
    request = make_request(serial=None, question="How often do I check the hydraulic oil?")
    assert refusal.precheck(request, load("text_only")) is None
