"""Track tension is a specification, so hybrid search can walk HAS_SPEC."""

from pathlib import Path

import pytest

from equip.answer import TemplateComposer
from equip.ingest.store import MemoryStore, ingest
from equip.retrieval.memory import MemoryRetriever
from equip.retrieval.route import route
from equip.schemas import AskRequest, Machine

ROOT = Path(__file__).parents[1]


def test_track_tension_is_not_a_generic_lookup() -> None:
    assert route("What is the PD-90 track tension?", set()) == "diagnose"
    assert route("What is the PD-90 track tension before serial 8000?", set()) == "diagnose"
    assert route("What is the PD-90 track tension from serial 8000?", set()) == "diagnose"
    assert route("What is the shop schedule?", set()) == "lookup"
    assert route("Which part is PD-1507?", {"part"}) == "parts"


def _retriever() -> MemoryRetriever:
    store = MemoryStore()
    ingest(store, ROOT / "data")
    return MemoryRetriever(store)


RETRIEVER = _retriever()


@pytest.mark.parametrize(
    ("serial", "spec", "value"),
    [(7999, "spec:pd90-track-low", 2800), (8000, "spec:pd90-track-high", 3100)],
)
def test_hybrid_track_tension_reaches_the_serial_spec(serial: int, spec: str, value: int) -> None:
    request = AskRequest(
        question="What is the PD-90 track tension?",
        machine=Machine(model="PD-90", serial=serial),
        mode="hybrid",
    )
    evidence = RETRIEVER.retrieve(request, ["dealer", "public"])
    assert evidence.route == "diagnose"
    assert any(
        step.rel == "HAS_SPEC" and step.dst == spec
        for path in evidence.paths
        for step in path.steps
    )
    assert any(fact.node_id == spec and fact.value == value for fact in evidence.facts)
    answer = TemplateComposer().compose(request, evidence)
    assert answer.status == "answered"
    assert str(value) in answer.text


@pytest.mark.parametrize(
    ("question", "serial", "spec", "value"),
    [
        (
            "What is the PD-90 track tension before serial 8000?",
            7999,
            "spec:pd90-track-low",
            2800,
        ),
        (
            "What is the PD-90 track tension from serial 8000?",
            8000,
            "spec:pd90-track-high",
            3100,
        ),
    ],
)
def test_serial_break_wording_reaches_has_spec(
    question: str, serial: int, spec: str, value: int
) -> None:
    request = AskRequest(
        question=question, machine=Machine(model="PD-90", serial=serial), mode="hybrid"
    )
    evidence = RETRIEVER.retrieve(request, ["dealer", "public"])
    assert evidence.route == "diagnose"
    assert any(
        step.rel == "HAS_SPEC" and step.dst == spec
        for path in evidence.paths
        for step in path.steps
    )
    assert any(fact.node_id == spec and fact.value == value for fact in evidence.facts)
