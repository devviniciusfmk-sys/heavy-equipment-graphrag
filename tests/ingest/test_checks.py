"""check_data flags a bad edge, a bad unit, a second conflict, and a loop."""

from __future__ import annotations

from dataclasses import replace

from equip.ingest import Edge, Graph, Node, Section, SpecProps, check_graph
from equip.ingest.model import Document


def _doc(doc_id: str) -> Document:
    return Document(doc_id, "service_manual", "Manual", "A", "2026-01-15", "dealer")


def _section(section_id: str, doc_id: str, status: str = "current") -> Section:
    return Section(section_id, doc_id, "Heading", "Body text for the check.", status, ("PX-210",))


def _spec(node_id: str, value: int, unit: str = "N·m") -> Node:
    return Node(node_id, "spec", node_id, (), SpecProps("torque", value, unit))


def _part(node_id: str) -> Node:
    return Node(node_id, "part", node_id, (), None)


def _edge(
    src: str, rel: str, dst: str, section_id: str, serials: str = "[1,5000)"
) -> Edge:
    return Edge(src, rel, dst, "PX-210", serials, section_id)


def _graph(edges: tuple[Edge, ...], extra_nodes: tuple[Node, ...] = ()) -> Graph:
    procedure = Node("procedure:replace-swing-seal", "procedure", "Replace", (), None)
    nodes = (
        procedure,
        _spec("spec:low", 210),
        _spec("spec:high", 245),
        _part("part:PX-7731-A"),
        _part("part:PX-7731-B"),
        *extra_nodes,
    )
    return Graph(
        documents=(_doc("manual"),),
        sections=(
            _section("manual#one", "manual"),
            _section("manual#two", "manual"),
        ),
        nodes=nodes,
        edges=edges,
        field_reports=(),
        planned_conflict=("manual#one", "manual#two"),
    )


def _passing() -> Graph:
    return _graph(
        (
            _edge("procedure:replace-swing-seal", "HAS_SPEC", "spec:low", "manual#one"),
            _edge("procedure:replace-swing-seal", "HAS_SPEC", "spec:high", "manual#two"),
            _edge(
                "part:PX-7731-A",
                "SUPERSEDED_BY",
                "part:PX-7731-B",
                "manual#one",
                "[1,)",
            ),
        )
    )


def test_passing_graph_has_no_problems() -> None:
    assert check_graph(_passing()) == []


def test_wrong_unit() -> None:
    graph = _passing()
    rebuilt: list[Node] = []
    for node in graph.nodes:
        if node.id == "spec:low" and node.spec is not None:
            rebuilt.append(replace(node, spec=replace(node.spec, unit="bar")))
        else:
            rebuilt.append(node)
    problems = check_graph(replace(graph, nodes=tuple(rebuilt)))
    assert any("wrong unit" in item and "bar" in item for item in problems)


def test_edge_without_source() -> None:
    graph = _passing()
    edges = tuple(
        replace(edge, section_id="missing#section") if edge.dst == "spec:low" else edge
        for edge in graph.edges
    )
    problems = check_graph(replace(graph, edges=edges))
    assert any(item.startswith("edge without source:") for item in problems)


def test_unplanned_overlap() -> None:
    graph = _passing()
    extra_section = _section("manual#three", "manual")
    third = _spec("spec:other", 199)
    extra = _edge("procedure:replace-swing-seal", "HAS_SPEC", "spec:other", "manual#three")
    problems = check_graph(
        replace(
            graph,
            sections=graph.sections + (extra_section,),
            nodes=graph.nodes + (third,),
            edges=graph.edges + (extra,),
        )
    )
    assert any(item.startswith("unplanned overlap:") for item in problems)


def test_planned_conflict_missing_when_ranges_do_not_overlap() -> None:
    graph = _passing()
    edges = tuple(
        replace(edge, serials="[5000,)") if edge.dst == "spec:high" else edge for edge in graph.edges
    )
    problems = check_graph(replace(graph, edges=edges))
    assert any(item.startswith("planned conflict missing:") for item in problems)


def test_superseded_overlap_is_not_a_conflict() -> None:
    graph = _passing()
    old = _section("manual#old", "manual", status="superseded")
    old_spec = _spec("spec:old", 190)
    old_edge = _edge("procedure:replace-swing-seal", "HAS_SPEC", "spec:old", "manual#old", "[1,)")
    problems = check_graph(
        replace(
            graph,
            sections=graph.sections + (old,),
            nodes=graph.nodes + (old_spec,),
            edges=graph.edges + (old_edge,),
        )
    )
    assert problems == []


def test_part_chain_loop() -> None:
    graph = _passing()
    edges = graph.edges + (
        _edge("part:PX-7731-B", "SUPERSEDED_BY", "part:PX-7731-A", "manual#one", "[1,)"),
    )
    problems = check_graph(replace(graph, edges=edges))
    assert any(item.startswith("part chain loops:") for item in problems)


def test_part_chain_with_two_steps_ends() -> None:
    graph = _passing()
    end = _part("part:PX-7731-C")
    edges = tuple(
        edge
        for edge in graph.edges
        if edge.rel != "SUPERSEDED_BY"
    ) + (
        _edge("part:PX-7731-A", "SUPERSEDED_BY", "part:PX-7731-B", "manual#one", "[1,)"),
        _edge("part:PX-7731-B", "SUPERSEDED_BY", "part:PX-7731-C", "manual#one", "[1,)"),
    )
    problems = check_graph(replace(graph, nodes=graph.nodes + (end,), edges=edges))
    assert problems == []
