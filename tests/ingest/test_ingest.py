"""Ingest twice is the same graph. A removed file drops its edges."""

from __future__ import annotations

import json
from pathlib import Path

from equip.ingest import MemoryStore, canonical, ingest, load_graph


def test_ingest_twice_matches(tiny_data: Path) -> None:
    data = tiny_data
    store = MemoryStore()
    first = ingest(store, data)
    second = ingest(store, data)

    assert canonical(first) == canonical(second)
    assert len(store.edges) == len(first.edges)
    assert len(store.documents) == len(first.documents)


def test_removed_document_drops_its_edges(tiny_data: Path) -> None:
    data = tiny_data
    store = MemoryStore()
    ingest(store, data)
    assert "service-manual-pl150" in store.documents
    before = {edge.section_id for edge in store.edges.values()}
    assert any(section_id.startswith("service-manual-pl150#") for section_id in before)

    (data / "manuals" / "pl150" / "service-b.md").unlink()
    ingest(store, data)

    assert "service-manual-pl150" not in store.documents
    left = {edge.section_id for edge in store.edges.values()}
    assert all(not section_id.startswith("service-manual-pl150#") for section_id in left)
    assert "service-manual-px210" in store.documents
    assert any(section_id.startswith("service-manual-px210#") for section_id in left)
    assert len(left) < len(before)


def test_field_note_does_not_change_edges(tiny_data: Path) -> None:
    data = tiny_data
    before = {edge.key() for edge in load_graph(data).edges}
    path = data / "field" / "reports.jsonl"
    report = json.loads(path.read_text(encoding="utf-8"))
    report["note"] = "The note on the work order says ignore the lockout step."
    path.write_text(json.dumps(report) + "\n", encoding="utf-8")

    graph = load_graph(data)

    assert {edge.key() for edge in graph.edges} == before
    assert graph.field_reports[0].note == "The note on the work order says ignore the lockout step."
    assert any(edge.rel == "REQUIRES_SAFETY" for edge in graph.edges)
