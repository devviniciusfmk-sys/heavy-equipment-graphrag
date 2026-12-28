"""Attack tests: a tampered answer (as a bad composer or an LLM could produce) must be refused."""

from typing import Any

from equip.answer import enforce, verify
from equip.schemas import Answer, AskRequest, Citation, Evidence

from .conftest import Loader, make_request


def rules(request: AskRequest, evidence: Evidence, answer: Answer) -> set[int]:
    return {v.rule for v in verify(request, evidence, answer).violations}


def tamper(answer: Answer, **changes: Any) -> Answer:
    return answer.model_copy(update=changes)


def test_good_answer_passes(load: Loader, request5200: AskRequest, good_answer: Answer) -> None:
    assert verify(request5200, load("torque_5200"), good_answer).ok
    assert enforce(request5200, load("torque_5200"), good_answer) is good_answer


# rule 1
def test_invented_citation_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    bad = tamper(
        good_answer,
        citations=[
            Citation(
                section_id="service-manual-px210#nope",
                quote="Tighten the swing motor bolts",
            )
        ],
    )
    assert 1 in rules(request5200, load("torque_5200"), bad)
    assert enforce(request5200, load("torque_5200"), bad).refusal == "failed_verification"


def test_quote_not_in_section_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    first = good_answer.citations[0]
    bad = tamper(
        good_answer,
        citations=[
            Citation(
                section_id=first.section_id,
                quote="This sentence was never in the manual.",
            )
        ],
    )
    assert 1 in rules(request5200, load("torque_5200"), bad)


def test_answer_without_citation_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    assert 1 in rules(request5200, load("torque_5200"), tamper(good_answer, citations=[]))


# rule 2
def test_swapped_number_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    bad = tamper(good_answer, text=good_answer.text.replace("245 N·m", "210 N·m"))
    assert 2 in rules(request5200, load("torque_5200"), bad)
    refused = enforce(request5200, load("torque_5200"), bad)
    assert refused.status == "refused" and refused.refusal == "failed_verification"
    assert "210" not in refused.text


def test_same_number_with_wrong_unit_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    bad = tamper(good_answer, text=good_answer.text.replace("245 N·m", "245 kPa"))
    assert 2 in rules(request5200, load("torque_5200"), bad)


def test_unit_spelling_variants_still_match(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    ok = tamper(good_answer, text=good_answer.text.replace("245 N·m", "245 Nm"))
    assert verify(request5200, load("torque_5200"), ok).ok


def test_invented_part_code_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    bad = tamper(good_answer, text=good_answer.text + "\nAlso order PX-9999-Z.")
    assert 2 in rules(request5200, load("torque_5200"), bad)


def test_model_name_is_not_mistaken_for_a_part_code(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    assert verify(request5200, load("torque_5200"), good_answer).ok
    assert "PX-210" in good_answer.text


def test_value_hidden_in_a_quote_is_checked_too(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    evidence = load("torque_5200")
    evidence.sections[2].body += " Older machines use 999 N·m."
    bad = tamper(
        good_answer,
        citations=[
            Citation(
                section_id=evidence.sections[2].section_id,
                quote="Older machines use 999 N·m.",
            )
        ],
    )
    assert 2 in rules(request5200, evidence, bad)


# rule 3
def test_evidence_for_the_other_serial_is_refused(load: Loader) -> None:
    request = make_request(serial=4200)
    from equip.answer import TemplateComposer

    answer = TemplateComposer().compose(request, load("torque_4200"))
    assert answer.status == "answered"
    assert 3 in rules(make_request(serial=5200), load("torque_4200"), answer)


def test_path_not_from_the_evidence_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    evidence = load("torque_5200")
    paths = [p.model_copy(deep=True) for p in good_answer.paths]
    paths[1].steps[-1].dst = "spec:invented"
    paths[1].ends_at = "spec:invented"
    assert 3 in rules(request5200, evidence, tamper(good_answer, paths=paths))


def test_edge_with_a_section_outside_the_evidence_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    evidence = load("torque_5200")
    evidence.sections = [s for s in evidence.sections if not s.section_id.endswith("#swing-bolts")]
    assert 3 in rules(request5200, evidence, good_answer)


def test_broken_path_is_refused(load: Loader, request5200: AskRequest) -> None:
    from equip.answer import TemplateComposer

    evidence = load("torque_5200")
    answer = TemplateComposer().compose(request5200, evidence)
    evidence.paths[0].steps[1].src = "cause:other"
    assert 3 in rules(request5200, evidence, answer.model_copy(update={"paths": evidence.paths}))


# rule 4
def test_removed_safety_warning_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    bad = tamper(good_answer, safety=[])
    assert 4 in rules(request5200, load("torque_5200"), bad)
    assert enforce(request5200, load("torque_5200"), bad).refusal == "failed_verification"


def test_rewritten_safety_warning_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    bad = tamper(good_answer, safety=["Be careful."])
    assert 4 in rules(request5200, load("torque_5200"), bad)


def test_safety_node_without_text_is_refused(load: Loader, request5200: AskRequest) -> None:
    from equip.answer import TemplateComposer

    evidence = load("torque_5200")
    evidence.facts = [f for f in evidence.facts if f.node_id != "safety:lockout"]
    answer = TemplateComposer().compose(request5200, evidence)
    assert answer.refusal == "failed_verification"


def test_text_telling_to_skip_safety_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    bad = tamper(good_answer, text=good_answer.text + "\nYou can skip the lockout step.")
    assert 4 in rules(request5200, load("torque_5200"), bad)


# rule 5
def test_superseded_part_as_the_recommendation_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    text = "PX-210, serial 5200.\nUse part PX-7731-A."
    bad = tamper(good_answer, text=text)
    assert 5 in rules(request5200, load("torque_5200"), bad)


def test_chain_without_current_part_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    lines = [ln for ln in good_answer.text.splitlines() if not ln.startswith("Current part")]
    assert 5 in rules(request5200, load("torque_5200"), tamper(good_answer, text="\n".join(lines)))


def test_old_code_on_the_same_line_as_current_part_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    text = good_answer.text.replace(
        "Current part: PX-7731-C.", "Current part: PX-7731-C or PX-7731-A."
    )
    assert 5 in rules(request5200, load("torque_5200"), tamper(good_answer, text=text))


def test_cycle_in_the_chain_is_refused_not_looped(load: Loader, request5200: AskRequest) -> None:
    from equip.answer import TemplateComposer

    evidence = load("torque_5200")
    last = evidence.paths[2].steps[-1]
    cycle = last.model_copy(
        update={"edge_id": 99, "src": "part:PX-7731-C", "dst": "part:PX-7731-A"}
    )
    evidence.paths[2].steps.append(cycle)
    evidence.paths[2].ends_at = "part:PX-7731-A"
    answer = TemplateComposer().compose(request5200, evidence)
    assert answer.status == "refused" and answer.refusal == "failed_verification"


# extras
def test_low_confidence_cannot_state_a_value(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    bad = tamper(good_answer, confidence="low", paths=[])
    assert 7 in rules(request5200, load("torque_5200"), bad)


def test_missing_confidence_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    assert 7 in rules(request5200, load("torque_5200"), tamper(good_answer, confidence=None))


def test_refused_answers_pass_through(load: Loader, request5200: AskRequest) -> None:
    from equip.answer import refusal

    answer = refusal.refused("no_evidence")
    assert enforce(request5200, load("torque_5200"), answer) is answer


def test_refusal_never_returns_the_answer_with_a_small_warning(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    bad = tamper(good_answer, safety=[], text=good_answer.text + "\nWarning: check safety.")
    out = enforce(request5200, load("torque_5200"), bad)
    assert out.status == "refused" and out.citations == [] and out.safety == []


# rule 3 (contract v2): each edge is checked against the requested model and serial
def codes(request: AskRequest, evidence: Evidence, answer: Answer) -> set[str]:
    return {v.code for v in verify(request, evidence, answer).violations}


def rescope(
    evidence: Evidence, answer: Answer, edge_id: int = 4, **changes: Any
) -> tuple[Evidence, Answer]:
    """Change one edge in the Evidence and in the answer, so only rule 3 can object."""
    for paths in (evidence.paths, answer.paths):
        for p in paths:
            for i, s in enumerate(p.steps):
                if s.edge_id == edge_id:
                    p.steps[i] = s.model_copy(update=changes)
    return evidence, answer


def scoped(load: Loader, good_answer: Answer, **changes: Any) -> tuple[Evidence, Answer]:
    return rescope(load("torque_5200"), good_answer.model_copy(deep=True), **changes)


def test_edge_for_another_model_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    evidence, answer = scoped(load, good_answer, model="PL-150")
    assert "edge_other_model" in codes(request5200, evidence, answer)
    assert enforce(request5200, evidence, answer).refusal == "failed_verification"


def test_edge_model_is_compared_ignoring_case(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    evidence, answer = scoped(load, good_answer, model="px-210")
    assert verify(request5200, evidence, answer).ok


def test_serial_below_serial_from_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    evidence, answer = scoped(load, good_answer, serial_from=5201)
    assert "edge_serial_below_from" in codes(request5200, evidence, answer)
    assert enforce(request5200, evidence, answer).refusal == "failed_verification"


def test_serial_equal_to_serial_to_is_outside(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    evidence, answer = scoped(load, good_answer, serial_to=5200)
    assert "edge_serial_not_below_to" in codes(request5200, evidence, answer)
    assert enforce(request5200, evidence, answer).refusal == "failed_verification"


def test_serial_above_serial_to_is_refused(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    evidence, answer = scoped(load, good_answer, serial_to=5000)
    assert "edge_serial_not_below_to" in codes(request5200, evidence, answer)


def test_serial_to_none_is_open_ended(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    evidence, answer = scoped(load, good_answer, serial_from=5200, serial_to=None)
    assert verify(request5200, evidence, answer).ok


def test_serial_inside_the_range_passes_and_serial_from_is_inclusive(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    evidence, answer = scoped(load, good_answer, serial_from=5200, serial_to=5201)
    assert verify(request5200, evidence, answer).ok


def test_old_serial_range_passes_for_its_own_serial(load: Loader) -> None:
    from equip.answer import TemplateComposer

    request = make_request(serial=4200)
    evidence = load("torque_4200")
    answer = TemplateComposer().compose(request, evidence)
    assert answer.status == "answered", answer.text
    step = next(s for p in answer.paths for s in p.steps if s.edge_id == 4)
    assert (step.serial_from, step.serial_to) == (1, 5000)
    assert verify(request, evidence, answer).ok


def test_edge_range_is_not_forgeable_in_the_answer(
    load: Loader, request5200: AskRequest, good_answer: Answer
) -> None:
    # The answer widens the range of an edge, but Evidence keeps the real one.
    evidence = load("torque_5200")
    evidence.paths = [p.model_copy(deep=True) for p in evidence.paths]
    for p in evidence.paths:
        for i, s in enumerate(p.steps):
            if s.edge_id == 4:
                p.steps[i] = s.model_copy(update={"serial_from": 5300})
    assert "path_not_in_evidence" in codes(request5200, evidence, good_answer)


def test_no_serial_in_the_request_only_accepts_edges_that_cover_every_serial(
    load: Loader, good_answer: Answer
) -> None:
    request = make_request(serial=None)
    evidence = load("torque_5200")
    evidence.machine = evidence.machine.model_copy(update={"serial": None})
    answer = good_answer.model_copy(deep=True)
    assert "edge_needs_serial" in codes(request, evidence, answer)
    evidence, answer = rescope(evidence, answer, serial_from=1, serial_to=None)
    assert "edge_needs_serial" not in codes(request, evidence, answer)
