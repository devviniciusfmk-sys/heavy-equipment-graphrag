"""Checks the briefing asks the corpus script to make."""

from __future__ import annotations

import re
from collections import defaultdict

from equip.ingest.model import MODELS, Graph, Node
from equip.ingest.parse import SYNTHETIC_NOTICE
from equip.ingest.ranges import bounds, overlaps

_LEGAL_UNITS = {"torque": "N·m", "pressure": "kPa"}


def check_graph(graph: Graph) -> list[str]:
    """Return problems. An empty list means the corpus passed."""
    problems: list[str] = []
    problems.extend(_edges_without_source(graph))
    problems.extend(_units(graph))
    problems.extend(_overlaps(graph))
    problems.extend(_chains(graph))
    return problems


def _edges_without_source(graph: Graph) -> list[str]:
    sections = {section.id: section for section in graph.sections}
    documents = {document.id for document in graph.documents}
    problems: list[str] = []
    for edge in graph.edges:
        section = sections.get(edge.section_id)
        if section is None or section.document_id not in documents:
            problems.append(
                f"edge without source: {edge.src} {edge.rel} {edge.dst} section {edge.section_id}"
            )
    return problems


def _units(graph: Graph) -> list[str]:
    problems: list[str] = []
    for node in graph.nodes:
        if node.kind != "spec":
            continue
        problems.extend(_one_unit(node))
    return problems


def _one_unit(node: Node) -> list[str]:
    if node.spec is None:
        return [f"wrong unit: {node.id} missing spec"]
    expected = _LEGAL_UNITS.get(node.spec.quantity)
    if expected is None or node.spec.unit != expected:
        return [f"wrong unit: {node.id} {node.spec.quantity} uses {node.spec.unit}"]
    return []


def _overlaps(graph: Graph) -> list[str]:
    current = {section.id for section in graph.sections if section.status == "current"}
    nodes = {node.id: node for node in graph.nodes}
    grouped: dict[tuple[str, str], list[tuple[str, str, int, str]]] = {}
    problems: list[str] = []
    for edge in graph.edges:
        if edge.rel != "HAS_SPEC" or edge.section_id not in current:
            continue
        node = nodes.get(edge.dst)
        if node is None or node.spec is None:
            problems.append(f"wrong unit: {edge.dst} missing spec")
            continue
        if bounds(edge.serials) is None:
            problems.append(f"serial range does not match: {edge.serials}")
            continue
        grouped.setdefault((edge.src, edge.model), []).append(
            (edge.section_id, edge.serials, node.spec.value, node.spec.unit)
        )
    pairs: set[frozenset[str]] = set()
    for items in grouped.values():
        for left_index, left in enumerate(items):
            for right in items[left_index + 1 :]:
                if left[0] == right[0]:
                    continue
                values_differ = (left[2], left[3]) != (right[2], right[3])
                if values_differ and overlaps(left[1], right[1]):
                    pairs.add(frozenset((left[0], right[0])))
    planned = frozenset(graph.planned_conflict)
    if len(planned) != 2:
        problems.append("planned conflict is not a pair of sections")
        return problems
    if planned not in pairs:
        problems.append("planned conflict missing: " + " ".join(sorted(planned)))
    for extra in sorted(pairs - {planned}, key=lambda item: sorted(item)):
        first, second = sorted(extra)
        problems.append(f"unplanned overlap: {first} {second}")
    return problems


def _chains(graph: Graph) -> list[str]:
    part_ids = {node.id for node in graph.nodes if node.kind == "part"}
    problems: list[str] = []
    for model in MODELS:
        succ: dict[str, set[str]] = {}
        for edge in graph.edges:
            if edge.rel == "SUPERSEDED_BY" and edge.model == model:
                succ.setdefault(edge.src, set()).add(edge.dst)
        for src in sorted(succ):
            problems.extend(_walk(src, model, succ, part_ids))
    return problems


def _walk(src: str, model: str, succ: dict[str, set[str]], part_ids: set[str]) -> list[str]:
    if src not in part_ids or len(succ[src]) != 1:
        return [f"part chain has no end: {src} model {model}"]
    seen: set[str] = set()
    node = src
    while node in succ:
        if node in seen:
            return [f"part chain loops: {src} model {model}"]
        if len(succ[node]) != 1:
            return [f"part chain has no end: {src} model {model}"]
        seen.add(node)
        nxt = next(iter(succ[node]))
        if nxt not in part_ids:
            return [f"part chain has no end: {src} model {model}"]
        node = nxt
    return []


_MEASURE = re.compile(r"(?<![\w.,+-])([0-9]+)\s+(N·m|kPa)\b")
_BOILERPLATE = ("this check is current", "it does not set a torque or a pressure")
_NOTICE_IN_BODY = (SYNTHETIC_NOTICE.removeprefix("> ").lower(), "synthetic pampa ironworks value")


def check_prose(graph: Graph) -> list[str]:
    """Check prose and compare measurements where sources can support an answer."""
    measurement_sources = {
        doc.id: "bulletin" if doc.kind == "service_bulletin" else "manual"
        for doc in graph.documents
        if doc.access != "internal" and doc.kind in {"service_manual", "service_bulletin"}
    }
    specs = {node.id: node.spec for node in graph.nodes if node.spec is not None}
    section_values: dict[str, set[tuple[int, str]]] = defaultdict(set)
    for edge in graph.edges:
        if edge.rel == "HAS_SPEC" and (spec := specs.get(edge.dst)) is not None:
            section_values[edge.section_id].add((spec.value, spec.unit))

    seen: dict[str, str] = {}
    problems: list[str] = []
    for section in graph.sections:
        normalized = " ".join(section.body.casefold().split())
        if any(phrase in normalized for phrase in _BOILERPLATE):
            problems.append(f"repeated manual boilerplate: {section.id}")
        first = seen.setdefault(normalized, section.id)
        if first != section.id:
            problems.append(f"duplicated manual prose: {first} {section.id}")
        if any(notice in normalized for notice in _NOTICE_IN_BODY):
            problems.append(f"synthetic notice belongs before the first heading: {section.id}")
        if source := measurement_sources.get(section.document_id):
            stated = {(int(value), unit) for value, unit in _MEASURE.findall(section.body)}
            if stated != section_values[section.id]:
                problems.append(f"{source} prose and spec values differ: {section.id}")
    return problems
