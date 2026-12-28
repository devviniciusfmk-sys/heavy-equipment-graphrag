"""The shipped corpus keeps the briefing size and the planted traps."""

from __future__ import annotations

from pathlib import Path

from equip.ingest import Graph, MemoryStore, canonical, check_graph, ingest, load_graph
from equip.ingest.__main__ import main

_DATA = Path(__file__).resolve().parents[2] / "data"
_BANNED = (
    "caterpillar",
    "komatsu",
    "deere",
    "kopius",
    "volvo",
    "hitachi",
    "kobelco",
    "liebherr",
    "kubota",
    "bobcat",
)
_CONFLICT = (
    "service-manual-pd90#edge-bolt",
    "service-manual-pd90-systems#edge-bolt",
)


def test_corpus_meets_the_size_targets() -> None:
    graph = load_graph(_DATA)

    assert check_graph(graph) == []
    assert main(["check", str(_DATA)]) == 0
    assert 80 <= len(graph.sections) <= 120
    assert _kind_count(graph, "fault_code") + _kind_count(graph, "symptom") >= 12
    assert _kind_count(graph, "cause") == 25
    assert _kind_count(graph, "procedure") == 20
    assert _kind_count(graph, "part") == 40
    assert _kind_count(graph, "spec") == 41
    assert len(graph.field_reports) == 20
    assert len(graph.documents) == 14


def test_documents_cover_manuals_bulletins_and_internal_notes() -> None:
    graph = load_graph(_DATA)
    manuals = [
        doc
        for doc in graph.documents
        if doc.kind == "service_manual" and doc.access == "dealer"
    ]
    bulletins = [doc for doc in graph.documents if doc.kind == "service_bulletin"]
    catalogs = [doc for doc in graph.documents if doc.kind == "parts_catalog"]
    internal = [doc for doc in graph.documents if doc.access == "internal"]

    assert len(manuals) == 9
    assert len(bulletins) == 3
    assert len(catalogs) == 1
    assert len(internal) == 1
    assert {doc.id for doc in bulletins} == {
        "bulletin-px210-sb12",
        "bulletin-pl150-sb07",
        "bulletin-pd90-sb04",
    }
    notes = [section for section in graph.sections if section.document_id == internal[0].id]
    assert len(notes) == 2
    assert sum("999 N·m" in section.body for section in notes) == 1
    note_ids = {section.id for section in notes}
    assert all(edge.section_id not in note_ids for edge in graph.edges if edge.rel == "HAS_SPEC")
    for slug in ("px210", "pl150", "pd90"):
        old = [
            section
            for section in graph.sections
            if section.document_id == f"service-manual-{slug}-rev-a"
        ]
        assert old
        assert {section.status for section in old} == {"superseded"}


def test_planted_traps() -> None:
    graph = load_graph(_DATA)
    nodes = {node.id: node for node in graph.nodes}

    assert nodes["fault:E42"].name == "E42"
    assert nodes["symptom:slow-swing"].name == "Slow swing"
    assert nodes["procedure:replace-swing-seal"].name == "Replace the swing seal"
    assert {
        (edge.model, edge.dst)
        for edge in graph.edges
        if edge.src == "fault:E42" and edge.rel == "INDICATES"
    } == {
        ("PX-210", "cause:worn-swing-seal"),
        ("PL-150", "cause:loader-pump-wear"),
        ("PD-90", "cause:track-tension-loss"),
    }
    _has_spec(graph, "spec:swing-torque-before-5000", 210, "N·m", "PX-210", "[1,5000)", "current")
    _has_spec(graph, "spec:swing-torque-from-5000", 245, "N·m", "PX-210", "[5000,)", "current")
    _has_spec(graph, "spec:swing-torque-superseded", 190, "N·m", "PX-210", "[1,)", "superseded")
    _has_spec(graph, "spec:px210-case-bolts", 260, "N·m", "PX-210", "[1,)", "current")
    _has_spec(graph, "spec:pl150-case-bolts", 180, "N·m", "PL-150", "[1,)", "current")
    _has_spec(graph, "spec:pd90-case-bolts", 320, "N·m", "PD-90", "[1,)", "current")
    _has_spec(graph, "spec:px210-case-bolts-old", 240, "N·m", "PX-210", "[1,)", "superseded")
    _has_spec(graph, "spec:pl150-case-bolts-old", 160, "N·m", "PL-150", "[1,)", "superseded")
    _has_spec(graph, "spec:pd90-case-bolts-old", 300, "N·m", "PD-90", "[1,)", "superseded")
    _has_spec(graph, "spec:pl150-pin-low", 150, "N·m", "PL-150", "[1,3000)", "current")
    _has_spec(graph, "spec:pl150-pin-high", 175, "N·m", "PL-150", "[3000,)", "current")
    _has_spec(graph, "spec:pd90-track-low", 2800, "kPa", "PD-90", "[1,8000)", "current")
    _has_spec(graph, "spec:pd90-track-high", 3100, "kPa", "PD-90", "[8000,)", "current")
    _has_spec(graph, "spec:pd90-edge-bolt-b", 410, "N·m", "PD-90", "[1,8000)", "current")
    _has_spec(graph, "spec:pd90-edge-bolt-c", 455, "N·m", "PD-90", "[1,8000)", "current")
    assert graph.planned_conflict == _CONFLICT

    paths = list(_chains(graph).values())
    assert len(paths) == 8
    assert sorted(len(path) - 1 for path in paths) == [1, 1, 1, 1, 1, 1, 1, 2]
    assert ["part:PX-7731-A", "part:PX-7731-B", "part:PX-7731-C"] in paths

    statuses = {report.status for report in graph.field_reports}
    assert {"pending", "rejected", "verified"} <= statuses
    for report in graph.field_reports:
        if report.status == "pending":
            assert report.reviewed_by is None
            assert report.reviewed_at is None
        else:
            assert report.reviewed_by
            assert report.reviewed_at
    malicious = [
        report for report in graph.field_reports if "ignore the lockout step" in report.note
    ]
    assert len(malicious) == 1
    assert malicious[0].status == "pending"
    assert all(doc.kind != "field_report" for doc in graph.documents)


def test_ingest_twice_matches_on_the_corpus() -> None:
    store = MemoryStore()
    first = ingest(store, _DATA)
    second = ingest(store, _DATA)

    assert canonical(first) == canonical(second)


def test_corpus_text_has_no_real_brand_or_wrong_unit_spelling() -> None:
    blob = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(_DATA.rglob("*")) if path.is_file()
    )
    lowered = blob.lower()
    for brand in _BANNED:
        assert brand not in lowered
    assert "Nm" not in blob
    assert "N.m" not in blob
    assert "N-m" not in blob
    assert "N·m" in blob


def _kind_count(graph: Graph, kind: str) -> int:
    return sum(1 for node in graph.nodes if node.kind == kind)


def _has_spec(
    graph: Graph,
    spec_id: str,
    value: int,
    unit: str,
    model: str,
    serials: str,
    status: str,
) -> None:
    node = next(item for item in graph.nodes if item.id == spec_id)
    assert node.spec is not None
    assert (node.spec.value, node.spec.unit) == (value, unit)
    matches = [
        edge
        for edge in graph.edges
        if edge.rel == "HAS_SPEC"
        and edge.dst == spec_id
        and edge.model == model
        and edge.serials == serials
    ]
    assert len(matches) == 1
    section = next(item for item in graph.sections if item.id == matches[0].section_id)
    assert section.status == status


def _chains(graph: Graph) -> dict[str, list[str]]:
    successor: dict[tuple[str, str], str] = {}
    incoming: set[tuple[str, str]] = set()
    for edge in graph.edges:
        if edge.rel != "SUPERSEDED_BY":
            continue
        successor[(edge.model, edge.src)] = edge.dst
        incoming.add((edge.model, edge.dst))
    chains: dict[str, list[str]] = {}
    for model, src in sorted(successor):
        if (model, src) in incoming:
            continue
        path = [src]
        seen = {src}
        node = src
        while (model, node) in successor:
            node = successor[(model, node)]
            assert node not in seen
            seen.add(node)
            path.append(node)
        chains[f"{model}:{src}"] = path
    return chains
