"""Turn parsed files into one graph. A second build of the same files matches."""

from __future__ import annotations

from pathlib import Path

from equip.ingest.errors import ParseError
from equip.ingest.model import (
    Document,
    Edge,
    Graph,
    Node,
    Section,
    SpecProps,
)
from equip.ingest.parse import EdgeSeed, NodeSeed, Parsed, load_parsed
from equip.ingest.ranges import bounds, overlaps

_CATALOG_DOCUMENT = Document(
    id="parts-catalog",
    kind="parts_catalog",
    title="Pampa Ironworks parts catalog",
    revision="2026-06",
    effective="2026-06-15",
    access="dealer",
)
_CATALOG_SECTION = Section(
    id="parts-catalog#index",
    document_id="parts-catalog",
    heading="Parts catalog",
    body=(
        "Synthetic Pampa Ironworks parts catalog for the PX-210, PL-150, and PD-90. "
        "A superseded part points at the next part. Do not use these values on a real machine."
    ),
    status="current",
    models=("PX-210", "PL-150", "PD-90"),
)
_EDGE_KINDS = {
    "INDICATES": ({"fault_code", "symptom"}, {"cause"}),
    "LOCATED_IN": ({"cause"}, {"component"}),
    "FIXED_BY": ({"cause"}, {"procedure"}),
    "REQUIRES_TOOL": ({"procedure"}, {"tool"}),
    "HAS_SPEC": ({"procedure"}, {"spec"}),
    "USES_PART": ({"procedure"}, {"part"}),
    "REQUIRES_SAFETY": ({"procedure"}, {"safety"}),
    "SUPERSEDED_BY": ({"part"}, {"part"}),
}


def load_graph(data_dir: Path) -> Graph:
    """Parse data_dir and build the graph. Raises ParseError with file and line."""
    return _build(load_parsed(data_dir))


def _build(parsed: Parsed) -> Graph:
    documents, sections = _documents(parsed)
    nodes = _nodes(parsed)
    _match_parts(parsed)
    edges = _edges(parsed, nodes)
    _reports(parsed, nodes, tuple(edges.values()))
    _planned(parsed, sections)
    return Graph(
        documents=tuple(sorted(documents, key=lambda item: item.id)),
        sections=tuple(sorted(sections, key=lambda item: item.id)),
        nodes=tuple(sorted(nodes.values(), key=lambda item: item.id)),
        edges=tuple(sorted(edges.values(), key=lambda item: item.key())),
        field_reports=tuple(sorted(parsed.reports, key=lambda item: item.id)),
        planned_conflict=_ordered_pair(parsed.planned_conflict),
    )


def _ordered_pair(sections: tuple[str, str]) -> tuple[str, str]:
    first, second = sorted(sections)
    return (first, second)


def _documents(parsed: Parsed) -> tuple[list[Document], list[Section]]:
    documents = [_CATALOG_DOCUMENT]
    sections = [_CATALOG_SECTION]
    seen_docs: set[str] = {_CATALOG_DOCUMENT.id}
    seen_sections: set[str] = {_CATALOG_SECTION.id}
    for manual in parsed.manuals:
        if manual.document.id in seen_docs:
            raise ParseError(manual.document.id, 2, "document id is repeated")
        seen_docs.add(manual.document.id)
        documents.append(manual.document)
        for section_id, heading, body, status, models in manual.sections:
            if section_id in seen_sections:
                raise ParseError(manual.document.id, 1, f"section id is repeated: {section_id}")
            seen_sections.add(section_id)
            sections.append(
                Section(
                    id=section_id,
                    document_id=manual.document.id,
                    heading=heading,
                    body=body,
                    status=status,
                    models=models,
                )
            )
    return documents, sections


def _nodes(parsed: Parsed) -> dict[str, Node]:
    nodes: dict[str, Node] = {}
    seeds: list[NodeSeed] = []
    for part in parsed.catalog_parts:
        seeds.append(NodeSeed(part.id, "part", part.name, None, part.path, part.line))
    for manual in parsed.manuals:
        seeds.extend(manual.nodes)
    for seed in seeds:
        current = nodes.get(seed.id)
        if current is None:
            nodes[seed.id] = Node(seed.id, seed.kind, seed.name, (), seed.spec)
            continue
        if current.kind != seed.kind or current.name != seed.name or current.spec != seed.spec:
            raise ParseError(seed.path, seed.line, "node does not match the earlier definition")
    return nodes


def _match_parts(parsed: Parsed) -> None:
    catalog = {part.id: part for part in parsed.catalog_parts}
    for part in parsed.catalog_parts:
        if part.superseded_by is None:
            continue
        successor = catalog.get(part.superseded_by)
        if successor is None:
            raise ParseError(part.path, part.line, "id is not defined: part")
        if successor.model != part.model:
            raise ParseError(part.path, part.line, "replacement part does not match the catalog model")

    for manual in parsed.manuals:
        for part in manual.parts:
            known = catalog.get(part.id)
            if known is None:
                raise ParseError(part.path, part.line, "part is not in the catalog")
            if known.model != part.model:
                raise ParseError(part.path, part.line, "manual part does not match the catalog model")
            if known.name != part.name or known.superseded_by != part.superseded_by:
                raise ParseError(part.path, part.line, "part does not match the catalog")
        for edge in manual.edges:
            if edge.rel != "USES_PART":
                continue
            known = catalog.get(edge.dst)
            if known is None:
                raise ParseError(edge.path, edge.line, "part is not in the catalog")
            if known.model != edge.model:
                raise ParseError(edge.path, edge.line, "procedure part does not match the catalog model")


def _edges(parsed: Parsed, nodes: dict[str, Node]) -> dict[tuple[str, str, str, str, str, str], Edge]:
    seeds: list[EdgeSeed] = []
    for part in parsed.catalog_parts:
        if part.superseded_by is None:
            continue
        seeds.append(
            EdgeSeed(
                src=part.id,
                rel="SUPERSEDED_BY",
                dst=part.superseded_by,
                model=part.model,
                serials=part.serials,
                section_id=part.section_id,
                path=part.path,
                line=part.line,
            )
        )
    for manual in parsed.manuals:
        seeds.extend(manual.edges)
    edges: dict[tuple[str, str, str, str, str, str], Edge] = {}
    grouped: dict[tuple[str, str, str], list[EdgeSeed]] = {}
    for seed in seeds:
        _endpoint(seed.src, _EDGE_KINDS[seed.rel][0], seed, nodes)
        _endpoint(seed.dst, _EDGE_KINDS[seed.rel][1], seed, nodes)
        edge = Edge(seed.src, seed.rel, seed.dst, seed.model, seed.serials, seed.section_id)
        edges.setdefault(edge.key(), edge)
        if seed.rel == "HAS_SPEC":
            grouped.setdefault((seed.section_id, seed.src, seed.model), []).append(seed)
    _reject_section_conflicts(grouped, nodes)
    return edges


def _endpoint(node_id: str, kinds: set[str], seed: EdgeSeed, nodes: dict[str, Node]) -> None:
    node = nodes.get(node_id)
    if node is None:
        raise ParseError(seed.path, seed.line, f"id is not defined: {node_id}")
    if node.kind not in kinds:
        raise ParseError(seed.path, seed.line, f"id has the wrong kind: {node_id}")


def _reject_section_conflicts(
    grouped: dict[tuple[str, str, str], list[EdgeSeed]], nodes: dict[str, Node]
) -> None:
    for seeds in grouped.values():
        for left_index, left in enumerate(seeds):
            left_spec = _spec(nodes[left.dst])
            for right in seeds[left_index + 1 :]:
                right_spec = _spec(nodes[right.dst])
                same_value = (left_spec.value, left_spec.unit) == (right_spec.value, right_spec.unit)
                if not same_value and overlaps(left.serials, right.serials):
                    raise ParseError(right.path, right.line, "section states two values for one range")


def _spec(node: Node) -> SpecProps:
    if node.spec is None:
        raise ParseError(node.id, 1, "spec is missing")
    return node.spec


def _reports(parsed: Parsed, nodes: dict[str, Node], edges: tuple[Edge, ...]) -> None:
    applicability: dict[tuple[str, str, str, str], list[tuple[int, int]]] = {}
    for edge in edges:
        if edge.rel not in {"INDICATES", "FIXED_BY"}:
            continue
        interval = bounds(edge.serials)
        if interval is not None:
            key = (edge.model, edge.src, edge.rel, edge.dst)
            applicability.setdefault(key, []).append(interval)
    for line_no, report in enumerate(parsed.reports, start=1):
        _known(nodes, report.symptom_id, "symptom", line_no)
        _known(nodes, report.cause_id, "cause", line_no)
        _known(nodes, report.procedure_id, "procedure", line_no)
        links = (
            (report.model, report.symptom_id, "INDICATES", report.cause_id),
            (report.model, report.cause_id, "FIXED_BY", report.procedure_id),
        )
        for link in links:
            if not any(lo <= report.serial < hi for lo, hi in applicability.get(link, [])):
                raise ParseError(
                    "field/reports.jsonl", line_no, "repair path does not match model and serial"
                )


def _known(nodes: dict[str, Node], node_id: str, kind: str, line_no: int) -> None:
    node = nodes.get(node_id)
    if node is None or node.kind != kind:
        raise ParseError("field/reports.jsonl", line_no, f"id is not defined: {node_id}")


def _planned(parsed: Parsed, sections: list[Section]) -> None:
    known = {section.id for section in sections}
    for section_id in parsed.planned_conflict:
        if section_id not in known:
            raise ParseError("planned_conflict.json", 1, f"section is not defined: {section_id}")
