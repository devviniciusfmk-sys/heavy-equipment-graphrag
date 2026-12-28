"""A full rebuild. The second run matches, and a missing file drops its edges."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from equip.ingest.build import load_graph
from equip.ingest.model import Document, Edge, FieldReport, Graph, Node, Section


class GraphStore(Protocol):
    def replace_with(self, graph: Graph) -> None: ...


@dataclass
class MemoryStore:
    documents: dict[str, Document] = field(default_factory=dict)
    sections: dict[str, Section] = field(default_factory=dict)
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: dict[tuple[str, str, str, str, str, str], Edge] = field(default_factory=dict)
    field_reports: dict[str, FieldReport] = field(default_factory=dict)

    def replace_with(self, graph: Graph) -> None:
        self.documents = {item.id: item for item in graph.documents}
        self.sections = {item.id: item for item in graph.sections}
        self.nodes = {item.id: item for item in graph.nodes}
        self.edges = {item.key(): item for item in graph.edges}
        self.field_reports = {item.id: item for item in graph.field_reports}


def ingest(store: GraphStore, data_dir: Path) -> Graph:
    """Replace the store with the files that are present now."""
    graph = load_graph(data_dir)
    store.replace_with(graph)
    return graph


def canonical(graph: Graph) -> str:
    """Stable text for one graph, including field notes and the planned conflict."""
    payload = {
        "documents": [
            {
                "access": item.access,
                "effective": item.effective,
                "id": item.id,
                "kind": item.kind,
                "revision": item.revision,
                "title": item.title,
            }
            for item in graph.documents
        ],
        "edges": [
            {
                "dst": item.dst,
                "model": item.model,
                "rel": item.rel,
                "section_id": item.section_id,
                "serials": item.serials,
                "src": item.src,
            }
            for item in graph.edges
        ],
        "field_reports": [
            {
                "cause_id": item.cause_id,
                "fixed": item.fixed,
                "id": item.id,
                "model": item.model,
                "note": item.note,
                "procedure_id": item.procedure_id,
                "reviewed_at": item.reviewed_at,
                "reviewed_by": item.reviewed_by,
                "serial": item.serial,
                "status": item.status,
                "symptom_id": item.symptom_id,
            }
            for item in graph.field_reports
        ],
        "nodes": [_node(item) for item in graph.nodes],
        "planned_conflict": list(graph.planned_conflict),
        "sections": [
            {
                "body": item.body,
                "document_id": item.document_id,
                "heading": item.heading,
                "id": item.id,
                "models": list(item.models),
                "status": item.status,
            }
            for item in graph.sections
        ],
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _node(item: Node) -> dict[str, object]:
    spec: dict[str, object] | None
    if item.spec is None:
        spec = None
    else:
        spec = {"quantity": item.spec.quantity, "unit": item.spec.unit, "value": item.spec.value}
    return {
        "aliases": list(item.aliases),
        "id": item.id,
        "kind": item.kind,
        "name": item.name,
        "spec": spec,
    }
