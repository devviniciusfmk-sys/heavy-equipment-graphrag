"""Card 45: a warning is shown only when it equals, character for character, the name in the
`| safety:<id> | <name> |` row of a section that is in Evidence, with a valid edge. No word lists."""

import pytest

from equip.answer import TemplateComposer, verify
from equip.schemas import AskRequest, Evidence

from .conftest import Loader

OLD = "Lock out and tag out the swing motor before you remove the seal."
SEAL = "service-manual-px210#swing-seal"
BULLETIN = "service-bulletin-px210#swing-bolts"


def set_warning(ev: Evidence, name: str, *, row: bool = True, fact: bool = True) -> None:
    for sec in ev.sections:
        if row:
            sec.body = sec.body.replace(OLD, name)
    for f in ev.facts:
        if fact and f.node_id == "safety:lockout":
            f.name = name


def compose(request: AskRequest, ev: Evidence) -> tuple[str, list[str], str | None]:
    a = TemplateComposer().compose(request, ev)
    return a.status, a.safety, a.refusal


def test_invented_warning_with_safety_words_is_refused(
    load: Loader, request5200: AskRequest
) -> None:
    ev = load("torque_5200")
    set_warning(ev, "Wear gloves, lock out the machine and stay clear.", row=False)
    assert compose(request5200, ev) == ("refused", [], "failed_verification")


def test_legitimate_warning_without_a_safety_word_is_shown(
    load: Loader, request5200: AskRequest
) -> None:
    ev = load("torque_5200")
    set_warning(ev, "Keep the area clear of people.")
    assert compose(request5200, ev) == ("answered", ["Keep the area clear of people."], None)


def test_correct_text_in_the_wrong_section_is_refused(
    load: Loader, request5200: AskRequest
) -> None:
    ev = load("torque_5200")
    for f in ev.facts:
        if f.node_id == "safety:lockout":
            f.section_id = BULLETIN
    assert compose(request5200, ev) == ("refused", [], "failed_verification")


@pytest.mark.parametrize(
    "mutate",
    [
        "case",
        "padding_inside",
        "prose_line",
        "no_pipe",
        "other_id",
        "section_absent",
        "other_serial_edge",
        "other_model_edge",
        "edge_section_absent",
    ],
)
def test_every_missing_proof_is_failed_verification(
    load: Loader, request5200: AskRequest, mutate: str
) -> None:
    ev = load("torque_5200")
    sec = next(s for s in ev.sections if s.section_id == SEAL)
    row = f"| safety:lockout | {OLD} |"
    fact = next(f for f in ev.facts if f.node_id == "safety:lockout")
    edge = next(st for p in ev.paths for st in p.steps if st.rel == "REQUIRES_SAFETY")
    if mutate == "case":
        fact.name = OLD.lower()
    elif mutate == "padding_inside":
        fact.name = OLD.replace("Lock out", "Lock  out")
    elif mutate == "prose_line":
        sec.body = sec.body.replace(row, f"safety:lockout {OLD}")
    elif mutate == "no_pipe":
        sec.body = sec.body.replace(row, f"| safety:lockout | {OLD}")
    elif mutate == "other_id":
        sec.body = sec.body.replace(row, f"| safety:isolation | {OLD} |")
    elif mutate == "section_absent":
        ev.sections = [s for s in ev.sections if s.section_id != SEAL]
    elif mutate == "other_serial_edge":
        edge.serial_from, edge.serial_to = 100, 5000
    elif mutate == "other_model_edge":
        edge.model = "PX-310"
    else:
        edge.section_id = "service-manual-px210#nowhere"
    status, safety, refusal = compose(request5200, ev)
    assert (status, safety, refusal) == ("refused", [], "failed_verification")


def test_a_row_of_another_edge_section_is_not_enough(load: Loader, request5200: AskRequest) -> None:
    ev = load("torque_5200")
    edge = next(st for p in ev.paths for st in p.steps if st.rel == "REQUIRES_SAFETY")
    edge.section_id = BULLETIN
    assert compose(request5200, ev)[2] == "failed_verification"


def test_the_table_row_is_never_a_citation(load: Loader, request5200: AskRequest) -> None:
    a = TemplateComposer().compose(request5200, load("torque_5200"))
    assert a.status == "answered" and a.safety == [OLD]
    assert not any("|" in c.quote or "safety:" in c.quote for c in a.citations)
    assert verify(request5200, load("torque_5200"), a).ok


def test_exact_row_name_is_the_only_text_in_safety(load: Loader, request5200: AskRequest) -> None:
    ev = load("torque_5200")
    a = TemplateComposer().compose(request5200, ev)
    for extra in ("Be careful.", OLD.upper(), OLD + " ", "Wear a helmet."):
        bad = a.model_copy(update={"safety": [*a.safety, extra]})
        assert any(
            v.code == "safety_text_not_in_table" for v in verify(request5200, ev, bad).violations
        )
