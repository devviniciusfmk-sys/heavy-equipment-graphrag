"""The focus: retrieval returns many paths (up to 90); the answer uses only what the question is about.

The Evidence here is simulated retrieval output (the contract shape) built on the fixtures; the
real corpus variant is in test_real_data.py."""

from __future__ import annotations

import copy

from equip.answer import TemplateComposer
from equip.answer.focus import focus
from equip.schemas import AskRequest, Evidence, Machine

from .conftest import Loader, make_request

OTHER = "service-manual-px210#case-bolts"


def _step(i: int, src: str, rel: str, dst: str, sid: str) -> dict:  # type: ignore[type-arg]
    return {
        "edge_id": i, "src": src, "rel": rel, "dst": dst, "section_id": sid,
        "model": "PX-210", "serial_from": 1, "serial_to": None,
    }  # fmt: skip


def noisy(load: Loader, conflict: bool = False) -> Evidence:
    """torque_5200 plus unrelated procedures, the way retrieval returns them."""
    raw = copy.deepcopy(load("torque_5200").model_dump())
    extra = [_step(20, "procedure:torque-case-bolts", "HAS_SPEC", "spec:case-bolts", OTHER)]
    facts = [
        {"node_id": "spec:case-bolts", "kind": "spec", "name": "Case bolt torque",
         "value": 260.0, "unit": "N·m", "section_id": OTHER}
    ]  # fmt: skip
    if conflict:
        extra.append(
            _step(21, "procedure:torque-case-bolts", "HAS_SPEC", "spec:case-bolts-b", OTHER + "-2")
        )
        facts.append(
            {"node_id": "spec:case-bolts-b", "kind": "spec", "name": "Case bolt torque",
             "value": 300.0, "unit": "N·m", "section_id": OTHER + "-2"}
        )  # fmt: skip
    for e in extra:
        raw["paths"].append({"steps": [e], "ends_at": e["dst"]})
    raw["facts"].extend(facts)
    if conflict:
        raw["sections"].append(
            {"section_id": OTHER + "-2", "heading": "Case bolts rev", "score": 0.4,
             "found_by": ["keyword"], "body": "Tighten the case bolts to 300 N·m."}
        )  # fmt: skip
    raw["sections"].append(
        {"section_id": OTHER, "heading": "Case bolts", "score": 0.4, "found_by": ["keyword"],
         "body": "Tighten the case bolts to 260 N·m."}
    )  # fmt: skip
    return Evidence.model_validate(raw)


def test_fault_question_keeps_only_paths_that_leave_the_fault(load: Loader) -> None:
    ev = noisy(load)
    answer = TemplateComposer().compose(make_request(), ev)
    assert answer.status == "answered", answer.text
    assert "245" in answer.text and "260" not in answer.text
    assert all("case-bolts" not in s.src + s.dst for p in answer.paths for s in p.steps)


def test_unrelated_conflict_does_not_block_the_answer(load: Loader) -> None:
    answer = TemplateComposer().compose(make_request(), noisy(load, conflict=True))
    assert answer.status == "answered", answer.text
    assert "245" in answer.text and "300" not in answer.text


def test_the_same_conflict_blocks_when_the_question_is_about_it(load: Loader) -> None:
    q = make_request(question="What is the case bolts torque?")
    answer = TemplateComposer().compose(q, noisy(load, conflict=True))
    assert answer.refusal == "conflicting_sources"
    assert OTHER in answer.text and OTHER + "-2" in answer.text  # both sections are cited


def test_procedure_words_pick_the_matching_procedure(load: Loader) -> None:
    q = make_request(question="What is the case bolts torque?")
    answer = TemplateComposer().compose(q, noisy(load))
    assert answer.status == "answered", answer.text
    assert "260" in answer.text and "245" not in answer.text


def test_no_shared_word_means_no_evidence(load: Loader) -> None:
    """A part outside the manual asks for confirmation. The field then returns no_evidence.

    Before: no_evidence on the first ask. After: needs_lockout_confirmation, then no_evidence
    when lockout_confirmed is true. The part is not in the manual, so the unknown words are
    not a value from the book.
    """
    question = "What is the torque of the lunar sampler actuator?"
    answer = TemplateComposer().compose(make_request(question=question), noisy(load))
    assert answer.status == "refused" and answer.refusal == "needs_lockout_confirmation"
    assert "260" not in answer.text and "245" not in answer.text
    confirmed = make_request(question=question)
    confirmed = confirmed.model_copy(update={"lockout_confirmed": True})
    missing = TemplateComposer().compose(confirmed, noisy(load))
    assert missing.status == "refused" and missing.refusal == "no_evidence"


def test_chain_question_gets_the_chain(load: Loader) -> None:
    q = make_request(question="Follow the replacement chain for PX-7731-A. Which kit is current?")
    answer = TemplateComposer().compose(q, noisy(load))
    assert answer.status == "answered", answer.text
    assert "PX-7731-C" in answer.text and "Replacement chain" in answer.text
    assert "260" not in answer.text


def test_chain_is_not_required_when_no_old_part_is_named(load: Loader) -> None:
    ev = load("torque_5200")
    request = make_request()
    good = TemplateComposer().compose(request, ev)
    lines = [ln for ln in good.text.splitlines() if "Replacement chain" not in ln]
    from equip.answer.verify import verify

    short = good.model_copy(update={"text": "\n".join(lines)})
    assert "PX-7731-A" not in short.text
    assert all(v.rule != 5 for v in verify(request, ev, short).violations)


def test_no_fault_in_the_question_means_no_cause_required(load: Loader) -> None:
    raw = load("torque_5200").model_dump()
    spec = next(s for p in raw["paths"] for s in p["steps"] if s["rel"] == "HAS_SPEC")
    raw["paths"] = [{"steps": [spec], "ends_at": spec["dst"]}]
    ev = Evidence.model_validate(raw)
    q = AskRequest(
        question="What is the swing bolt torque?", machine=Machine(model="PX-210", serial=5200)
    )
    answer = TemplateComposer().compose(q, ev)
    assert answer.status == "answered", answer.text
    assert "245" in answer.text


def test_a_cited_fault_still_needs_its_cause(load: Loader) -> None:
    raw = load("torque_5200").model_dump()
    raw["paths"] = [p for p in raw["paths"] if all(s["rel"] == "INDICATES" for s in p["steps"])]
    raw["paths"] = raw["paths"] or [
        {"steps": [_step(1, "fault:E42", "INDICATES", "cause:worn-swing-seal", "service-manual-px210#fault-e42")],
         "ends_at": "cause:worn-swing-seal"}
    ]  # fmt: skip
    ev = Evidence.model_validate(raw)
    answer = TemplateComposer().compose(make_request(), ev)
    assert answer.status != "answered" or answer.confidence == "low"


def test_focus_keeps_whole_original_paths_only(load: Loader) -> None:
    ev = noisy(load)
    f = focus(make_request(), ev)
    original = {tuple(s.edge_id for s in p.steps) for p in ev.paths}
    assert {tuple(s.edge_id for s in p.steps) for p in f.evidence.paths} <= original
    assert f.dropped_paths == 1


def test_text_only_evidence_is_left_alone(load: Loader) -> None:
    raw = load("torque_5200").model_dump()
    raw["paths"] = []
    ev = Evidence.model_validate(raw)
    assert focus(make_request(), ev).evidence == ev
