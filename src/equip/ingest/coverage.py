"""Check that the corpus's serial changes and conflict can be found by diagnosis."""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from typing import NamedTuple

from equip.ingest.model import MODELS, Graph
from equip.ingest.ranges import bounds


class ApplicableEdge(NamedTuple):
    dst: str
    section_id: str
    start: int
    stop: int


class ReachableSpec(NamedTuple):
    section_id: str
    start: int
    stop: int
    value: int


def check_coverage(graph: Graph) -> list[str]:
    paths = reachable_specs(graph)
    models_with_split: set[str] = set()
    planned = set(graph.planned_conflict)
    reachable_conflict = False
    for (model, _, _, quantity, _), specs in paths.items():
        for left, right in combinations(specs, 2):
            if left.value == right.value:
                continue
            if quantity == "torque" and (left.stop == right.start or right.stop == left.start):
                models_with_split.add(model)
            if {left.section_id, right.section_id} == planned and (
                max(left.start, right.start) < min(left.stop, right.stop)
            ):
                reachable_conflict = True

    problems = [
        f"no reachable torque change by serial: {model}"
        for model in MODELS
        if model not in models_with_split
    ]
    if not reachable_conflict:
        problems.append(f"planned conflict is unreachable: {' '.join(graph.planned_conflict)}")
    return problems


def reachable_specs(graph: Graph) -> dict[tuple[str, str, str, str, str], set[ReachableSpec]]:
    """Group reachable values by model, diagnostic seed, procedure, quantity, and unit."""
    visible = {doc.id for doc in graph.documents if doc.access in {"public", "dealer"}}
    current = {
        section.id
        for section in graph.sections
        if section.document_id in visible and section.status == "current"
    }
    nodes = {node.id: node for node in graph.nodes}
    outgoing: dict[tuple[str, str, str], list[ApplicableEdge]] = defaultdict(list)
    for edge in graph.edges:
        interval = bounds(edge.serials)
        if edge.section_id in current and interval is not None:
            outgoing[edge.model, edge.rel, edge.src].append(
                ApplicableEdge(edge.dst, edge.section_id, *interval)
            )

    result: dict[tuple[str, str, str, str, str], set[ReachableSpec]] = defaultdict(set)
    for (model, rel, seed), diagnoses in outgoing.items():
        if rel != "INDICATES":
            continue
        for diagnosis in diagnoses:
            for repair in outgoing.get((model, "FIXED_BY", diagnosis.dst), []):
                for spec in outgoing.get((model, "HAS_SPEC", repair.dst), []):
                    node = nodes.get(spec.dst)
                    start = max(diagnosis.start, repair.start, spec.start)
                    stop = min(diagnosis.stop, repair.stop, spec.stop)
                    if start < stop and node is not None and node.spec is not None:
                        key = (model, seed, repair.dst, node.spec.quantity, node.spec.unit)
                        result[key].add(ReachableSpec(spec.section_id, start, stop, node.spec.value))
    return result
