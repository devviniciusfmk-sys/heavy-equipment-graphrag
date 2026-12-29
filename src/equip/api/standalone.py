"""Serve the PostgreSQL manuals through the same pipeline as the demo."""

import os

from fastapi import FastAPI

from equip.answer import TemplateComposer
from equip.api import create_app
from equip.api.repository import PostgresRepository
from equip.integration import from_postgres
from equip.retrieval import PostgresRetriever
from equip.schemas import AskRequest, Evidence


class EmptyRetriever:
    """Base for the recording fixture in tests/test_api_cli.py only."""

    def retrieve(self, request: AskRequest, access: list[str]) -> Evidence:
        return Evidence(
            route="lookup",
            machine=request.machine,
            sections=[],
            paths=[],
            facts=[],
            truncated=False,
        )


def build_app() -> FastAPI:
    if os.getenv("DATABASE_URL"):
        retriever, composer = from_postgres()
    else:
        # Keep the Compose default without changing the importing process's environment.
        retriever = PostgresRetriever("postgresql://equip@127.0.0.1:5432/equip")
        composer = TemplateComposer()
    return create_app(PostgresRepository(retriever.dsn), retriever, composer)


app = build_app()
