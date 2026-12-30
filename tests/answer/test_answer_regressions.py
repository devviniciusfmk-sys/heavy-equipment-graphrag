"""Six answer regressions, each with its own test. Evidence is simulated from the fixtures;
real corpus data is in test_real_data.py. No case rule, no per-example exception."""

from __future__ import annotations

from equip.answer import TemplateComposer, verify
from equip.answer._graph import label
from equip.schemas import Answer, Evidence

from .conftest import Loader, make_request
from .test_focus import noisy


def torque_before_5000(load: Loader) -> Evidence:
    """torque_4200 with the sentence that was once dropped: the number 5000 is only a
    serial limit of the edge."""
    ev = load("torque_4200")
    for s in ev.sections:
        if s.section_id.endswith("#swing-bolts"):
            s.body = "Before serial 5000 the seal torque is 210 N·m. For later serials see the bulletin."
    return ev


# 1. multi_hop-06 shape: the question names the old part, the path is only the chain
def test_chain_question_writes_the_whole_chain_and_the_current_part(load: Loader) -> None:
    raw = load("torque_5200").model_dump()
    chain = [p for p in raw["paths"] if any(s["rel"] == "SUPERSEDED_BY" for s in p["steps"])]
    raw["paths"] = [{"steps": [s for s in p["steps"] if s["rel"] == "SUPERSEDED_BY"], "ends_at": p["ends_at"]} for p in chain]
    ev = Evidence.model_validate(raw)
    q = make_request(question="Follow the replacement chain for PX-7731-A. Which kit is current?")
    answer = TemplateComposer().compose(q, ev)
    assert answer.status == "answered", answer.text
    assert "Current part: PX-7731-C" in answer.text
    assert "PX-7731-A was superseded by PX-7731-B" in answer.text
    assert "PX-7731-B was superseded by PX-7731-C" in answer.text
    assert verify(q, ev, answer).ok


# 2. no_evidence-04 shape: one shared word is not enough
def test_one_shared_word_is_no_evidence(load: Loader) -> None:
    question = "What is the swing housing torque in the internal draft shop note?"
    evidence = noisy(load)
    # Before: the first answer confirmed, and the field then returned no_evidence.
    # After: one shared word is not the part, so both answers are no_evidence.
    for confirmed in (False, True):
        q = make_request(question=question).model_copy(update={"lockout_confirmed": confirmed})
        answer = TemplateComposer().compose(q, evidence)
        assert answer.refusal == "no_evidence", confirmed
        assert "260" not in answer.text and "245" not in answer.text


def test_half_of_the_content_words_is_enough(load: Loader) -> None:
    q = make_request(question="What is the swing bolt torque?")
    assert TemplateComposer().compose(q, noisy(load)).status == "answered"


# 3. conflict refusal cites the sections (also in test_refusal and test_real_data)
def test_conflict_refusal_has_a_citation_for_each_section(load: Loader) -> None:
    q = make_request(question="What is the case bolts torque?")
    answer = TemplateComposer().compose(q, noisy(load, conflict=True))
    assert answer.refusal == "conflicting_sources"
    assert {c.section_id for c in answer.citations} == {
        "service-manual-px210#case-bolts",
        "service-manual-px210#case-bolts-2",
    }


# 4. every value written has a citation with the same value and unit
def test_value_before_a_serial_break_is_cited_with_the_serial_limit(load: Loader) -> None:
    q = make_request(serial=4200, question="Fault E42 on the swing motor, what is the bolt torque?")
    ev = torque_before_5000(load)
    answer = TemplateComposer().compose(q, ev)
    assert answer.status == "answered", answer.text
    assert "210 N·m" in answer.text
    assert any("210 N·m" in c.quote for c in answer.citations)
    assert verify(q, ev, answer).ok


def test_value_without_a_citation_of_that_value_is_refused(load: Loader) -> None:
    q = make_request(serial=4200, question="Fault E42 on the swing motor, what is the bolt torque?")
    ev = torque_before_5000(load)
    good = TemplateComposer().compose(q, ev)
    bad: Answer = good.model_copy(
        update={"citations": [c for c in good.citations if "210 N·m" not in c.quote]}
    )
    assert "value_not_in_citation" in {v.code for v in verify(q, ev, bad).violations}


def test_a_value_with_another_unit_in_the_citation_does_not_count(load: Loader) -> None:
    q = make_request(serial=4200, question="Fault E42 on the swing motor, what is the bolt torque?")
    ev = torque_before_5000(load)
    good = TemplateComposer().compose(q, ev)
    swapped = [c.model_copy(update={"quote": c.quote.replace("210 N·m", "210 kPa")}) for c in good.citations]
    bad = good.model_copy(update={"citations": swapped})
    assert not verify(q, ev, bad).ok


# 6. labels keep the model code
def test_label_writes_the_model_code() -> None:
    assert label("spec:px210-case-bolts") == "PX-210 case bolts"
    assert label("spec:pd90-case-bolts") == "PD-90 case bolts"
    assert label("spec:pl150-linkage") == "PL-150 linkage"
