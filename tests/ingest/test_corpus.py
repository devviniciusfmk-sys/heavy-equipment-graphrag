"""The shipped corpus keeps the briefing size and the planted traps."""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from equip.ingest import Graph, MemoryStore, canonical, check_graph, ingest, load_graph
from equip.ingest.__main__ import main
from equip.ingest.coverage import check_coverage, reachable_specs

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
    assert _kind_count(graph, "part") == 42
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


@pytest.mark.parametrize(
    ("model", "seed", "procedure", "serial", "expected"),
    [
        ("PX-210", "fault:E42", "replace-swing-seal", 4999, {210}),
        ("PX-210", "fault:E42", "replace-swing-seal", 5000, {245}),
        ("PL-150", "symptom:arm-pin-play", "replace-pin-bushing", 2999, {150}),
        ("PL-150", "symptom:arm-pin-play", "replace-pin-bushing", 3000, {175}),
        ("PD-90", "symptom:unusual-noise", "replace-sprocket", 7999, {560}),
        ("PD-90", "symptom:unusual-noise", "replace-sprocket", 8000, {585}),
    ],
)
def test_torque_is_reachable_on_both_sides_of_serial_change(
    model: str, seed: str, procedure: str, serial: int, expected: set[int]
) -> None:
    path = (model, seed, f"procedure:{procedure}", "torque", "N·m")
    specs = reachable_specs(load_graph(_DATA))[path]
    assert {spec.value for spec in specs if spec.start <= serial < spec.stop} == expected


def test_pd90_prompt_reaches_both_conflicting_manuals() -> None:
    graph = load_graph(_DATA)
    symptom = next(node for node in graph.nodes if node.id == "symptom:bent-cutting-edge")
    assert symptom.name == "Cutting edge is bent"
    specs = reachable_specs(graph)[
        ("PD-90", symptom.id, "procedure:replace-cutting-edge", "torque", "N·m")
    ]
    assert {(spec.section_id, spec.value) for spec in specs if spec.start <= 4000 < spec.stop} == {
        (_CONFLICT[0], 410),
        (_CONFLICT[1], 455),
    }


def test_coverage_rejects_a_diagnosis_outside_the_conflicting_serials() -> None:
    graph = load_graph(_DATA)
    edges = tuple(
        replace(edge, serials="[8000,)")
        if edge.rel == "INDICATES" and edge.src == "symptom:bent-cutting-edge"
        else edge
        for edge in graph.edges
    )
    assert any(
        error.startswith("planned conflict is unreachable:")
        for error in check_coverage(replace(graph, edges=edges))
    )


def test_coverage_rejects_a_model_without_a_reachable_torque_change() -> None:
    graph = load_graph(_DATA)
    edges = tuple(edge for edge in graph.edges if edge.src != "symptom:arm-pin-play")
    assert "no reachable torque change by serial: PL-150" in check_coverage(
        replace(graph, edges=edges)
    )


@pytest.mark.parametrize(
    ("file", "old", "new", "error"),
    [
        (
            "manuals/pl150/service-b.md",
            "| Arm pin play | cause:loose-pin-bushing |",
            "| Arm pin play | cause:loader-pump-wear |",
            "repair path does not match model and serial",
        ),
        (
            "manuals/px210/bulletin.md",
            "The excavator handover records shutdown time",
            "This check is current. The excavator handover records shutdown time",
            "repeated manual boilerplate",
        ),
        (
            "manuals/px210/bulletin.md",
            "245 | N·m",
            "999 | N·m",
            "bulletin prose and spec values differ",
        ),
        (
            "manuals/pl150/service-b.md",
            "| tool:filter-wrench | part:PL-2205 |",
            "| tool:filter-wrench | part:PX-8801 |",
            "procedure part does not match the catalog model",
        ),
        (
            "manuals/pl150/service-b.md",
            "| part:PL-2205 | Return filter element current |",
            "| part:PX-2205 | Return filter element current |",
            "manual part does not match the catalog model",
        ),
        (
            "parts/catalog.csv",
            "Return filter element,part:PX-2205,PX-210",
            "Return filter element,part:PL-2205,PX-210",
            "replacement part does not match the catalog model",
        ),
        (
            "manuals/px210/service-b.md",
            "210 | N·m",
            "999 | N·m",
            "manual prose and spec values differ",
        ),
        (
            "manuals/px210/service-b.md",
            "210 N·m",
            "999 N·m",
            "manual prose and spec values differ",
        ),
        (
            "parts/catalog.csv",
            "Accumulator bladder current,-,PX-210",
            "Accumulator bladder current,-,PL-150",
            "part id prefix does not match the catalog model",
        ),
    ],
)
def test_corpus_cli_rejects_invalid_source(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    file: str,
    old: str,
    new: str,
    error: str,
) -> None:
    corpus = tmp_path / "data"
    shutil.copytree(_DATA, corpus)
    candidate = corpus / file
    text = candidate.read_text(encoding="utf-8")
    assert text.count(old) == 1
    candidate.write_text(text.replace(old, new), encoding="utf-8")
    assert main(["check_data.py", str(corpus)]) == 1
    assert error in capsys.readouterr().err


def test_report_model_must_match_the_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    corpus = tmp_path / "data"
    shutil.copytree(_DATA, corpus)
    reports = corpus / "field" / "reports.jsonl"
    lines = reports.read_text(encoding="utf-8").splitlines()
    report = json.loads(lines[0])
    report["model"] = "PD-90"
    lines[0] = json.dumps(report)
    reports.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert main(["check_data.py", str(corpus)]) == 1
    assert "field/reports.jsonl:1: repair path does not match model and serial" in capsys.readouterr().err
