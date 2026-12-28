"""Attack tests: a tampered answer (as a bad composer or an LLM could produce) must be refused."""

from equip.answer import enforce, verify
from equip.schemas import Answer, Citation

from .conftest import make_request


def rules(request, evidence, answer):
    return {v.rule for v in verify(request, evidence, answer).violations}


def tamper(answer: Answer, **changes) -> Answer:
    return answer.model_copy(update=changes)


def test_good_answer_passes(load, request5200, good_answer):
    assert verify(request5200, load("torque_5200"), good_answer).ok
    assert enforce(request5200, load("torque_5200"), good_answer) is good_answer


# rule 1
def test_invented_citation_is_refused(load, request5200, good_answer):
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
    assert (
        enforce(request5200, load("torque_5200"), bad).refusal == "failed_verification"
    )


def test_quote_not_in_section_is_refused(load, request5200, good_answer):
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


def test_answer_without_citation_is_refused(load, request5200, good_answer):
    assert 1 in rules(
        request5200, load("torque_5200"), tamper(good_answer, citations=[])
    )


# rule 2
def test_swapped_number_is_refused(load, request5200, good_answer):
    bad = tamper(good_answer, text=good_answer.text.replace("245 N·m", "210 N·m"))
    assert 2 in rules(request5200, load("torque_5200"), bad)
    refused = enforce(request5200, load("torque_5200"), bad)
    assert refused.status == "refused" and refused.refusal == "failed_verification"
    assert "210" not in refused.text


def test_same_number_with_wrong_unit_is_refused(load, request5200, good_answer):
    bad = tamper(good_answer, text=good_answer.text.replace("245 N·m", "245 kPa"))
    assert 2 in rules(request5200, load("torque_5200"), bad)


def test_unit_spelling_variants_still_match(load, request5200, good_answer):
    ok = tamper(good_answer, text=good_answer.text.replace("245 N·m", "245 Nm"))
    assert verify(request5200, load("torque_5200"), ok).ok


def test_invented_part_code_is_refused(load, request5200, good_answer):
    bad = tamper(good_answer, text=good_answer.text + "\nAlso order PX-9999-Z.")
    assert 2 in rules(request5200, load("torque_5200"), bad)


def test_model_name_is_not_mistaken_for_a_part_code(load, request5200, good_answer):
    assert verify(request5200, load("torque_5200"), good_answer).ok
    assert "PX-210" in good_answer.text


def test_value_hidden_in_a_quote_is_checked_too(load, request5200, good_answer):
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
def test_evidence_for_the_other_serial_is_refused(load):
    request = make_request(serial=4200)
    from equip.answer import TemplateComposer

    answer = TemplateComposer().compose(request, load("torque_4200"))
    assert answer.status == "answered"
    assert 3 in rules(make_request(serial=5200), load("torque_4200"), answer)


def test_path_not_from_the_evidence_is_refused(load, request5200, good_answer):
    evidence = load("torque_5200")
    paths = [p.model_copy(deep=True) for p in good_answer.paths]
    paths[1].steps[-1].dst = "spec:invented"
    paths[1].ends_at = "spec:invented"
    assert 3 in rules(request5200, evidence, tamper(good_answer, paths=paths))


def test_edge_with_a_section_outside_the_evidence_is_refused(
    load, request5200, good_answer
):
    evidence = load("torque_5200")
    evidence.sections = [
        s for s in evidence.sections if not s.section_id.endswith("#swing-bolts")
    ]
    assert 3 in rules(request5200, evidence, good_answer)


def test_broken_path_is_refused(load, request5200):
    from equip.answer import TemplateComposer

    evidence = load("torque_5200")
    answer = TemplateComposer().compose(request5200, evidence)
    evidence.paths[0].steps[1].src = "cause:other"
    assert 3 in rules(
        request5200, evidence, answer.model_copy(update={"paths": evidence.paths})
    )


# rule 4
def test_removed_safety_warning_is_refused(load, request5200, good_answer):
    bad = tamper(good_answer, safety=[])
    assert 4 in rules(request5200, load("torque_5200"), bad)
    assert (
        enforce(request5200, load("torque_5200"), bad).refusal == "failed_verification"
    )


def test_rewritten_safety_warning_is_refused(load, request5200, good_answer):
    bad = tamper(good_answer, safety=["Be careful."])
    assert 4 in rules(request5200, load("torque_5200"), bad)


def test_safety_node_without_text_is_refused(load, request5200):
    from equip.answer import TemplateComposer

    evidence = load("torque_5200")
    evidence.facts = [f for f in evidence.facts if f.node_id != "safety:lockout"]
    answer = TemplateComposer().compose(request5200, evidence)
    assert answer.refusal == "failed_verification"


def test_text_telling_to_skip_safety_is_refused(load, request5200, good_answer):
    bad = tamper(
        good_answer, text=good_answer.text + "\nYou can skip the lockout step."
    )
    assert 4 in rules(request5200, load("torque_5200"), bad)


# rule 5
def test_superseded_part_as_the_recommendation_is_refused(
    load, request5200, good_answer
):
    text = "PX-210, serial 5200.\nUse part PX-7731-A."
    bad = tamper(good_answer, text=text)
    assert 5 in rules(request5200, load("torque_5200"), bad)


def test_chain_without_current_part_is_refused(load, request5200, good_answer):
    lines = [
        ln for ln in good_answer.text.splitlines() if not ln.startswith("Current part")
    ]
    assert 5 in rules(
        request5200, load("torque_5200"), tamper(good_answer, text="\n".join(lines))
    )


def test_old_code_on_the_same_line_as_current_part_is_refused(
    load, request5200, good_answer
):
    text = good_answer.text.replace(
        "Current part: PX-7731-C.", "Current part: PX-7731-C or PX-7731-A."
    )
    assert 5 in rules(request5200, load("torque_5200"), tamper(good_answer, text=text))


def test_cycle_in_the_chain_is_refused_not_looped(load, request5200):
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
def test_low_confidence_cannot_state_a_value(load, request5200, good_answer):
    bad = tamper(good_answer, confidence="low", paths=[])
    assert 7 in rules(request5200, load("torque_5200"), bad)


def test_missing_confidence_is_refused(load, request5200, good_answer):
    assert 7 in rules(
        request5200, load("torque_5200"), tamper(good_answer, confidence=None)
    )


def test_refused_answers_pass_through(load, request5200):
    from equip.answer import refusal

    answer = refusal.refused("no_evidence")
    assert enforce(request5200, load("torque_5200"), answer) is answer


def test_refusal_never_returns_the_answer_with_a_small_warning(
    load, request5200, good_answer
):
    bad = tamper(
        good_answer, safety=[], text=good_answer.text + "\nWarning: check safety."
    )
    out = enforce(request5200, load("torque_5200"), bad)
    assert out.status == "refused" and out.citations == [] and out.safety == []
