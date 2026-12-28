"""Production retrieval and verified composition for the two local stores."""

import os
from pathlib import Path

from equip.answer import TemplateComposer
from equip.ingest import MemoryStore, ingest
from equip.retrieval import MemoryRetriever, PostgresRetriever


def from_postgres() -> tuple[PostgresRetriever, TemplateComposer]:
    return PostgresRetriever(os.environ["DATABASE_URL"]), TemplateComposer()


def from_corpus() -> tuple[MemoryRetriever, TemplateComposer]:
    store = MemoryStore()
    ingest(store, Path("data"))
    return MemoryRetriever(store), TemplateComposer()
