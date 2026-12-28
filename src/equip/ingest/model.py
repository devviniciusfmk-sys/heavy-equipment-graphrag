"""In-memory copy of the frozen tables. No database driver."""

from __future__ import annotations

from dataclasses import dataclass

MODELS = ("PX-210", "PL-150", "PD-90")
RELATIONS = (
    "INDICATES",
    "LOCATED_IN",
    "FIXED_BY",
    "REQUIRES_TOOL",
    "HAS_SPEC",
    "USES_PART",
    "REQUIRES_SAFETY",
    "SUPERSEDED_BY",
)


@dataclass(frozen=True)
class Document:
    id: str
    kind: str
    title: str
    revision: str
    effective: str
    access: str


@dataclass(frozen=True)
class Section:
    id: str
    document_id: str
    heading: str
    body: str
    status: str
    models: tuple[str, ...]


@dataclass(frozen=True)
class SpecProps:
    quantity: str
    value: int
    unit: str


@dataclass(frozen=True)
class Node:
    id: str
    kind: str
    name: str
    aliases: tuple[str, ...]
    spec: SpecProps | None


@dataclass(frozen=True)
class Edge:
    src: str
    rel: str
    dst: str
    model: str
    serials: str
    section_id: str

    def key(self) -> tuple[str, str, str, str, str, str]:
        return (self.src, self.rel, self.dst, self.model, self.serials, self.section_id)


@dataclass(frozen=True)
class FieldReport:
    id: str
    model: str
    serial: int
    symptom_id: str
    cause_id: str
    procedure_id: str
    fixed: bool
    note: str
    status: str
    reviewed_by: str | None
    reviewed_at: str | None


@dataclass(frozen=True)
class Graph:
    documents: tuple[Document, ...]
    sections: tuple[Section, ...]
    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]
    field_reports: tuple[FieldReport, ...]
    planned_conflict: tuple[str, str]
