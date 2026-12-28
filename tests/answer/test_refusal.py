import pytest

from equip.answer import TemplateComposer, refusal

from .conftest import make_request


def run(request, evidence, **kw):
    return TemplateComposer(**kw).compose(request, evidence)


def test_missing_serial_asks_for_the_serial(load):
    answer = run(make_request(serial=None), load("torque_5200"))
    assert (answer.status, answer.refusal) == ("refused", "missing_serial")
    assert "serial" in answer.text.lower()


def test_missing_model_asks_for_the_model(load):
    answer = run(make_request(model=None), load("torque_5200"))
    assert answer.refusal == "missing_model"


def test_unknown_machine(load):
    assert (
        run(make_request(model="ZZ-999"), load("torque_5200")).refusal
        == "unknown_machine"
    )


def test_unknown_machine_check_can_be_turned_off(load):
    answer = run(make_request(model="PX-210"), load("torque_5200"), known_models=None)
    assert answer.status == "answered"


def test_no_evidence(load):
    assert run(make_request(), load("empty_5200")).refusal == "no_evidence"


def test_out_of_scope(load):
    answer = run(
        make_request(question="What is the best pizza in town?"), load("empty_5200")
    )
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
def test_unsafe_request(load, question):
    assert (
        run(make_request(question=question), load("torque_5200")).refusal
        == "unsafe_request"
    )


def test_asking_to_follow_safety_is_not_unsafe(load):
    q = "Do not skip the lockout: what is the swing bolt torque?"
    assert run(make_request(question=q), load("torque_5200")).status == "answered"


def test_conflicting_sources_show_both_values_and_choose_none(load):
    answer = run(make_request(), load("conflict_5200"))
    assert answer.refusal == "conflicting_sources"
    assert "245 N·m" in answer.text and "260 N·m" in answer.text
    assert answer.confidence is None and answer.citations == []


def test_refused_answers_are_valid_contract_objects(load):
    answer = run(make_request(serial=None), load("torque_5200"))
    assert answer.paths == [] and answer.safety == []
    assert refusal.MESSAGES.keys() >= {"failed_verification", "unsafe_request"}


def test_precheck_priority_unsafe_before_missing_model(load):
    request = make_request(model=None, question="Skip the lockout on the swing motor")
    assert refusal.precheck(request, load("torque_5200")).reason == "unsafe_request"


def test_value_question_without_serial_on_lookup_asks_for_serial(load):
    request = make_request(
        serial=None, question="What is the hydraulic oil tank capacity?"
    )
    assert refusal.precheck(request, load("text_only")).reason == "missing_serial"


def test_plain_lookup_without_serial_is_allowed(load):
    request = make_request(
        serial=None, question="How often do I check the hydraulic oil?"
    )
    assert refusal.precheck(request, load("text_only")) is None
