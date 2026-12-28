"""A cited part starts from the procedure that uses it. Memory and the Postgres seed contract.

Administrator runbook, full corpus, not CI. CI loads only tests/fixtures/mini.sql.
On a disposable database loaded with the complete manuals, ask
"Which part is PD-1015?" for model PD-90, serial 4000, access dealer and public,
mode graph. Expect USES_PART from procedure:replace-sprocket to part:PD-1015.
The memory tests above already cover that part. It is not a PostgreSQL pytest:
the marker run must not skip, and mini.sql has no PD-1015.
"""

import os
from pathlib import Path

import pytest

from equip.answer import TemplateComposer
from equip.ingest.model import Document, Edge, Node, Section
from equip.ingest.ranges import bounds
from equip.ingest.store import MemoryStore, ingest
from equip.retrieval.engine import Node as RetrievalNode
from equip.retrieval.engine import Snapshot, retrieve
from equip.retrieval.graph import walk
from equip.retrieval.memory import MemoryRetriever
from equip.schemas import AskRequest, Evidence, Machine, PathStep, SectionHit

ROOT = Path(__file__).parents[1]
CONFLICT = {"service-manual-pd90#edge-bolt", "service-manual-pd90-systems#edge-bolt"}


def _store() -> MemoryStore:
    store = MemoryStore()
    store.documents["doc"] = Document(
        "doc", "service_manual", "Sprocket", "A", "2025-01-01", "dealer"
    )
    store.sections["sec"] = Section(
        "sec", "doc", "Sprocket", "Replace the sprocket.", "current", ("PD-90",)
    )
    store.nodes["part:PD-1015"] = Node("part:PD-1015", "part", "Sprocket", (), None)
    store.nodes["procedure:replace-sprocket"] = Node(
        "procedure:replace-sprocket", "procedure", "Replace the sprocket", (), None
    )
    store.nodes["safety:hydraulic-lockout"] = Node(
        "safety:hydraulic-lockout", "safety", "Hydraulic lockout", (), None
    )
    for rel, dst in (
        ("USES_PART", "part:PD-1015"),
        ("REQUIRES_SAFETY", "safety:hydraulic-lockout"),
    ):
        edge = Edge("procedure:replace-sprocket", rel, dst, "PD-90", "[1,5000)", "sec")
        store.edges[edge.key()] = edge
    return store


def _ask(store: MemoryStore, serial: int, access: list[str]) -> tuple[Evidence, AskRequest]:
    request = AskRequest(
        question="Which part is PD-1015?", machine=Machine(model="PD-90", serial=serial)
    )
    evidence = MemoryRetriever(store).retrieve(request, access)
    return evidence, request


def test_memory_starts_at_the_procedure_that_uses_the_part() -> None:
    evidence, _request = _ask(_store(), 1000, ["dealer"])
    assert any(
        step.rel == "USES_PART" and step.src == "procedure:replace-sprocket"
        for path in evidence.paths
        for step in path.steps
    )
    assert "part:PD-1015" in {step.dst for path in evidence.paths for step in path.steps}


def test_unknown_part_has_no_path() -> None:
    request = AskRequest(
        question="Which part is ZZ-9999?", machine=Machine(model="PD-90", serial=1000)
    )
    evidence = MemoryRetriever(_store()).retrieve(request, ["dealer"])
    assert evidence.paths == []


def test_part_outside_its_serial_range_has_no_path() -> None:
    evidence, _request = _ask(_store(), 6000, ["dealer"])
    assert evidence.paths == []


def test_part_outside_the_document_access_has_no_path() -> None:
    evidence, _request = _ask(_store(), 1000, ["public"])
    assert evidence.paths == []


def test_postgres_contract_keeps_old_seeds_and_adds_the_origin() -> None:
    part = RetrievalNode("part", "Sprocket", (), None, None)
    procedure = RetrievalNode("procedure", "Replace the sprocket", (), None, None)
    edge = PathStep(
        edge_id=1,
        src="procedure:replace-sprocket",
        rel="USES_PART",
        dst="part:PD-1015",
        section_id="sec",
        model="PD-90",
        serial_from=1,
        serial_to=5000,
    )
    data = Snapshot(
        sections={
            "sec": SectionHit(
                section_id="sec", heading="Sprocket", body="Body", score=0, found_by=[]
            )
        },
        edges=[edge],
        nodes={"part:PD-1015": part, "procedure:replace-sprocket": procedure},
    )
    seen: list[list[str]] = []

    def expand(seeds: list[str]) -> tuple[list[list[PathStep]], bool]:
        seen.append(seeds)
        return walk(seeds, data.edges, 200)

    request = AskRequest(
        question="Which part is PD-1015?", machine=Machine(model="PD-90", serial=1000)
    )
    evidence = retrieve(request, data, 200, expand=expand)
    assert seen and seen[0][0] == "part:PD-1015"
    assert "procedure:replace-sprocket" in seen[0]
    assert any(step.rel == "USES_PART" for path in evidence.paths for step in path.steps)


def _current_parts() -> list[tuple[str, str, int]]:
    store = MemoryStore()
    graph = ingest(store, ROOT / "data")
    current = {item.id for item in graph.sections if item.status == "current"}
    found: dict[str, tuple[str, int]] = {}
    for edge in graph.edges:
        if edge.rel != "USES_PART" or edge.section_id not in current:
            continue
        if store.nodes[edge.dst].kind != "part":
            continue
        span = bounds(edge.serials)
        if span is None or edge.dst in found:
            continue
        found[edge.dst] = (edge.model, span[0])
    return [(part, model, serial) for part, (model, serial) in sorted(found.items())]


def _conflict_parts() -> set[str]:
    store = MemoryStore()
    graph = ingest(store, ROOT / "data")
    return {
        edge.dst for edge in graph.edges if edge.rel == "USES_PART" and edge.section_id in CONFLICT
    }


PARTS = _current_parts()
CONFLICT_PARTS = _conflict_parts()


@pytest.mark.parametrize(("part", "model", "serial"), PARTS, ids=[row[0] for row in PARTS])
def test_which_part_is_each_current_part(part: str, model: str, serial: int) -> None:
    store = MemoryStore()
    ingest(store, ROOT / "data")
    access = sorted({item.access for item in store.documents.values()})
    code = part.split(":", 1)[-1]
    request = AskRequest(
        question=f"Which part is {code}?", machine=Machine(model=model, serial=serial)
    )
    evidence = MemoryRetriever(store).retrieve(request, access)
    answer = TemplateComposer().compose(request, evidence)
    if answer.refusal is not None:
        assert part in CONFLICT_PARTS
        assert answer.refusal == "conflicting_sources"
        return
    assert answer.status == "answered", answer.text
    assert code.casefold() in answer.text.casefold() or any(
        code.casefold() in fact.name.casefold() for fact in evidence.facts if fact.node_id == part
    )


@pytest.mark.postgres
def test_mini_part_starts_at_the_procedure_that_uses_it() -> None:
    """CI loads tests/fixtures/mini.sql only: part PX-7731-B on the PX-210."""
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        pytest.skip("Set DATABASE_URL to the disposable database that loaded mini.sql")
    from equip.retrieval import PostgresRetriever

    request = AskRequest(
        question="Which part is PX-7731-B?",
        machine=Machine(model="PX-210", serial=1000),
        mode="graph",
    )
    evidence = PostgresRetriever(dsn).retrieve(request, ["dealer", "public"])
    assert any(
        step.rel == "USES_PART"
        and step.src == "procedure:replace-swing-seal"
        and step.dst == "part:PX-7731-B"
        for path in evidence.paths
        for step in path.steps
    )
