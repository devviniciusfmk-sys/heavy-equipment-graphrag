"""Deterministic ingest for the Pampa Ironworks corpus."""

from equip.ingest.build import load_graph
from equip.ingest.checks import check_graph
from equip.ingest.errors import ParseError
from equip.ingest.model import (
    Document,
    Edge,
    FieldReport,
    Graph,
    Node,
    Section,
    SpecProps,
)
from equip.ingest.postgres import PostgresStore
from equip.ingest.store import MemoryStore, canonical, ingest

__all__ = [
    "Document",
    "Edge",
    "FieldReport",
    "Graph",
    "MemoryStore",
    "Node",
    "ParseError",
    "PostgresStore",
    "Section",
    "SpecProps",
    "canonical",
    "check_graph",
    "ingest",
    "load_graph",
]
