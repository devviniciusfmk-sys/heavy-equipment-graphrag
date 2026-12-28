"""Adapter for the ingest MemoryStore, including rebuilds after construction."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from equip.retrieval.engine import Node, Snapshot, retrieve
from equip.retrieval.graph import path_step_from_edge
from equip.schemas import AskRequest, Evidence, SectionHit


class Document(Protocol):
    @property
    def access(self) -> str: ...


class Section(Protocol):
    @property
    def document_id(self) -> str: ...
    @property
    def models(self) -> tuple[str, ...]: ...
    @property
    def status(self) -> str: ...
    @property
    def heading(self) -> str: ...
    @property
    def body(self) -> str: ...


class Spec(Protocol):
    @property
    def value(self) -> int: ...
    @property
    def unit(self) -> str: ...


class StoredNode(Protocol):
    @property
    def kind(self) -> str: ...
    @property
    def name(self) -> str: ...
    @property
    def aliases(self) -> tuple[str, ...]: ...
    @property
    def spec(self) -> Spec | None: ...


class Report(Protocol):
    @property
    def status(self) -> str: ...
    @property
    def fixed(self) -> bool: ...
    @property
    def model(self) -> str: ...
    @property
    def cause_id(self) -> str: ...


class Store(Protocol):
    @property
    def documents(self) -> Mapping[str, Document]: ...
    @property
    def sections(self) -> Mapping[str, Section]: ...
    @property
    def nodes(self) -> Mapping[str, StoredNode]: ...
    @property
    def edges(self) -> Mapping[tuple[str, str, str, str, str, str], object]: ...
    @property
    def field_reports(self) -> Mapping[str, Report]: ...


class MemoryRetriever:
    def __init__(self, store: Store, budget: int = 200):
        self.store = store
        if not 1 <= budget <= 200:
            raise ValueError("budget must be between 1 and 200")
        self.budget = budget

    def retrieve(self, request: AskRequest, access: list[str]) -> Evidence:
        model = (request.machine.model or "").upper()
        serial = request.machine.serial
        data = Snapshot()
        if not model or serial is None:
            return retrieve(request, data, self.budget)
        sections = self.store.sections
        restricted: set[str] = set()
        applicable: set[str] = set()
        for i, (src, rel, dst, m, r, sid) in enumerate(sorted(self.store.edges), 1):
            if m != model:
                continue
            restricted.add(sid)
            s = sections[sid]
            if (
                model not in s.models
                or s.status != "current"
                or self.store.documents[s.document_id].access not in access
            ):
                continue
            step = path_step_from_edge(
                edge_id=i, src=src, rel=rel, dst=dst, model=m, serials=r, section_id=sid
            )
            if serial < step.serial_from or (
                step.serial_to is not None and serial >= step.serial_to
            ):
                continue
            applicable.add(sid)
            data.edges.append(step)
            for k in (src, dst):
                n = self.store.nodes[k]
                spec = n.spec
                data.nodes[k] = Node(
                    n.kind,
                    n.name,
                    n.aliases,
                    spec.value if spec else None,
                    spec.unit if spec else None,
                )
        outside_range = restricted - applicable
        for sid, s in sections.items():
            if sid in outside_range:
                continue
            if (
                model in s.models
                and s.status == "current"
                and self.store.documents[s.document_id].access in access
            ):
                data.sections[sid] = SectionHit(
                    section_id=sid, heading=s.heading, body=s.body, found_by=[], score=0
                )
        for report in self.store.field_reports.values():
            if report.model == model and report.status == "verified" and report.fixed:
                data.repairs[report.cause_id] = data.repairs.get(report.cause_id, 0) + 1
        return retrieve(request, data, self.budget)
