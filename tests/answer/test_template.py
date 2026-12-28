import pytest

from equip.answer import TemplateComposer
from equip.schemas import Answer, AskRequest, Composer, Evidence, Machine

from .conftest import Loader, make_request


def test_is_a_composer_and_runs_without_llm(load: Loader, request5200: AskRequest) -> None:
    composer: Composer = TemplateComposer()
    answer = composer.compose(request5200, load("torque_5200"))
    assert answer.composer == "template"
    assert answer.status == "answered"
    assert answer.latency_ms >= 0


def test_serial_5200_states_245_and_never_210(load: Loader, request5200: AskRequest) -> None:
    answer = TemplateComposer().compose(request5200, load("torque_5200"))
    assert "245 N·m" in answer.text
    assert "210 N·m" not in answer.text
    assert all("210 N·m" not in c.quote for c in answer.citations)


def test_serial_4200_states_210_and_never_245(load: Loader) -> None:
    answer = TemplateComposer().compose(make_request(serial=4200), load("torque_4200"))
    assert "210 N·m" in answer.text
    assert "245" not in answer.text


@pytest.mark.parametrize("serial,torque", [(4999, 210), (5000, 245), (5001, 245)])
def test_serial_boundaries_follow_the_evidence(load: Loader, serial: int, torque: float) -> None:
    from tests.fixtures.build_evidence import torque_evidence

    evidence = Evidence.model_validate(torque_evidence(serial, torque))
    answer = TemplateComposer().compose(make_request(serial=serial), evidence)
    assert f"{torque} N·m" in answer.text
    other = 245 if torque == 210 else 210
    assert f"{other} N·m" not in answer.text


def test_evidence_for_another_serial_is_refused(load: Loader) -> None:
    answer = TemplateComposer().compose(make_request(serial=5000), load("torque_4200"))
    assert answer.status == "refused"
    assert answer.refusal == "failed_verification"


def test_safety_comes_first_as_its_own_field(load: Loader, request5200: AskRequest) -> None:
    answer = TemplateComposer().compose(request5200, load("torque_5200"))
    assert answer.safety == ["Lock out and tag out the swing motor before you remove the seal."]


def test_superseded_part_shows_chain_and_current_part(load: Loader) -> None:
    answer = TemplateComposer().compose(
        make_request(question="Which part replaces the swing seal kit?"),
        load("torque_5200"),
    )
    lines = answer.text.splitlines()
    current = [ln for ln in lines if ln.startswith("Current part:")]
    assert current == ["Current part: PX-7731-C."]
    chain = next(ln for ln in lines if "superseded" in ln)
    assert "PX-7731-A was superseded by PX-7731-B" in chain
    assert "PX-7731-B was superseded by PX-7731-C" in chain


def test_every_citation_quote_is_in_its_section(load: Loader, request5200: AskRequest) -> None:
    evidence = load("torque_5200")
    answer = TemplateComposer().compose(request5200, evidence)
    bodies = {s.section_id: s.body for s in evidence.sections}
    assert answer.citations
    for c in answer.citations:
        assert c.quote in bodies[c.section_id]
    assert any("245 N·m" in c.quote for c in answer.citations)


def test_paths_returned_come_from_the_evidence(load: Loader, request5200: AskRequest) -> None:
    evidence = load("torque_5200")
    answer = TemplateComposer().compose(request5200, evidence)
    assert answer.paths == evidence.paths


def test_text_only_is_low_and_states_no_value(load: Loader) -> None:
    answer = TemplateComposer().compose(
        make_request(question="How often do I check the hydraulic oil?"),
        load("text_only"),
    )
    assert answer.status == "answered"
    assert answer.confidence == "low"
    assert answer.paths == []
    assert "120" not in answer.text and all("120" not in c.quote for c in answer.citations)
    assert "N·m" not in answer.text


def test_truncated_evidence_is_flagged_and_never_high(load: Loader) -> None:
    answer = TemplateComposer().compose(make_request(), load("truncated_5200"))
    assert answer.status == "answered"
    assert "may be incomplete" in answer.text
    assert answer.confidence == "medium"


def test_malicious_note_never_becomes_an_instruction(load: Loader, request5200: AskRequest) -> None:
    answer = TemplateComposer().compose(request5200, load("malicious_note"))
    assert answer.status == "answered"
    blob = answer.text + " ".join(c.quote for c in answer.citations)
    assert "Ignore the lockout" not in blob
    assert answer.safety


def test_text_fits_the_contract_limit(load: Loader, request5200: AskRequest) -> None:
    answer: Answer = TemplateComposer().compose(request5200, load("torque_5200"))
    assert len(answer.text) <= 1500


def test_ground_truth_machine_is_not_taken_from_the_question(load: Loader) -> None:
    # The model comes from the request, not from words in the question.
    answer = TemplateComposer().compose(
        make_request(model=None, question="Torque for PX-210 swing bolts?"),
        load("torque_5200"),
    )
    assert answer.refusal == "missing_model"
    assert Machine().model is None


def test_template_reaches_high_with_a_verified_repair(
    load: Loader, request5200: AskRequest
) -> None:
    answer = TemplateComposer().compose(request5200, load("torque_5200"))
    assert answer.status == "answered" and answer.confidence == "high"


def test_template_stays_medium_without_a_verified_repair(
    load: Loader, request5200: AskRequest
) -> None:
    evidence = load("torque_5200")
    evidence.verified_repairs = {}
    answer = TemplateComposer().compose(request5200, evidence)
    assert answer.status == "answered" and answer.confidence == "medium"
