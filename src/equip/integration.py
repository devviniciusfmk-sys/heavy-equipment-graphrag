"""Production retrieval and verified composition for the two local stores."""

import os
from pathlib import Path
from typing import overload

from equip.answer import TemplateComposer
from equip.ingest import MemoryStore, ingest
from equip.retrieval import MemoryRetriever, PostgresRetriever
from equip.schemas import Answer, AskRequest


class CorpusAsker:
    """Object returned when from_corpus receives the corpus directory."""

    def __init__(self, retriever: MemoryRetriever, composer: TemplateComposer) -> None:
        self.retriever = retriever
        self.composer = composer

    def ask(self, request: AskRequest) -> Answer:
        # Omitted clearance reads public and dealer manuals. An empty list stays empty.
        access = ["public", "dealer"] if request.clearance is None else list(request.clearance)
        return self.composer.compose(request, self.retriever.retrieve(request, access))


def from_postgres() -> tuple[PostgresRetriever, TemplateComposer]:
    return PostgresRetriever(os.environ["DATABASE_URL"]), TemplateComposer()


def _corpus_dir(root: Path) -> Path:
    """Read manuals from root, or from its parent when the call points at data/corpus."""
    if (root / "manuals").is_dir():
        return root
    parent = root.parent
    if (parent / "manuals").is_dir() and (parent / "parts" / "catalog.csv").is_file():
        return parent
    return root


@overload
def from_corpus() -> tuple[MemoryRetriever, TemplateComposer]: ...


@overload
def from_corpus(root: Path) -> CorpusAsker: ...


def from_corpus(
    root: Path | None = None,
) -> tuple[MemoryRetriever, TemplateComposer] | CorpusAsker:
    store = MemoryStore()
    if root is None:
        ingest(store, Path("data"))
        return MemoryRetriever(store), TemplateComposer()
    ingest(store, _corpus_dir(root))
    return CorpusAsker(MemoryRetriever(store), TemplateComposer())
