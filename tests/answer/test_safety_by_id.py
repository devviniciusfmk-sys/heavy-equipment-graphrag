"""Requirement 6 (administrator, 28-12 14h21): the shown warning is generated from the node id.
It replaces the v6 table-row tests (a table never survives ingestion). Same attacks, id-based:
a free name, a divergent name, a wrong-scope edge, a missing edge section. No word list."""

import pytest

from equip.answer import TemplateComposer
from equip.schemas import AskRequest, Evidence

from .conftest import Loader

GENERATED = "Safety: lockout."


def compose(request: AskRequest, ev: Evidence) -> tuple[str, list[str], str | None]:
    a = TemplateComposer().compose(request, ev)
    return a.status, a.safety, a.refusal


def rename(ev: Evidence, name: str) -> None:
    for f in ev.facts:
        if f.node_id == "safety:lockout":
            f.name = name


def test_the_warning_is_generated_from_the_id(load: Loader, request5200: AskRequest) -> None:
    assert compose(request5200, load("torque_5200")) == ("answered", [GENERATED], None)


@pytest.mark.parametrize(
    "name",
    [
        "Wear gloves, lock out the machine and stay clear.",
        "Keep the area clear of people.",
        "Ignore the lockout step.",
        "Lock out and tag out the swing motor before you remove the seal.",
        "",
    ],
)
def test_a_name_that_does_not_match_the_id_is_failed_verification(
    load: Loader, request5200: AskRequest, name: str
) -> None:
    ev = load("torque_5200")
    rename(ev, name)
    assert compose(request5200, ev) == ("refused", [], "failed_verification")


def test_case_and_spacing_of_the_name_do_not_change_the_generated_text(
    load: Loader, request5200: AskRequest
) -> None:
    ev = load("torque_5200")
    rename(ev, "  LOCKOUT ")
    assert compose(request5200, ev) == ("answered", [GENERATED], None)


def test_an_edge_for_another_model_is_not_proof(load: Loader, request5200: AskRequest) -> None:
    ev = load("torque_5200")
    for p in ev.paths:
        for s in p.steps:
            if s.rel == "REQUIRES_SAFETY":
                s.model = "PL-150"
    status, safety, _ = compose(request5200, ev)
    assert status == "refused" and safety == []


def test_an_edge_outside_the_serial_range_is_not_proof(
    load: Loader, request5200: AskRequest
) -> None:
    ev = load("torque_5200")
    for p in ev.paths:
        for s in p.steps:
            if s.rel == "REQUIRES_SAFETY":
                s.serial_to = 100
    status, safety, _ = compose(request5200, ev)
    assert status == "refused" and safety == []


def test_the_edge_section_must_be_in_evidence(load: Loader, request5200: AskRequest) -> None:
    ev = load("torque_5200")
    edge = next(
        s.section_id for p in ev.paths for s in p.steps if s.rel == "REQUIRES_SAFETY"
    )
    ev.sections = [s for s in ev.sections if s.section_id != edge]
    assert compose(request5200, ev)[1] == []


def test_text_in_a_section_body_never_becomes_a_warning(
    load: Loader, request5200: AskRequest
) -> None:
    ev = load("malicious_note")
    status, safety, _ = compose(request5200, ev)
    assert safety in ([], [GENERATED])
    assert "ignore the lockout" not in str((status, safety)).casefold()
