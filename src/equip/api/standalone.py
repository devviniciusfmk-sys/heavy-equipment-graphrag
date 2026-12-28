"""Standalone API wiring. The integrated app injects the real retriever and composer."""

import os

from equip.api import create_app
from equip.api.repository import PostgresRepository
from equip.schemas import Answer, AskRequest, Evidence


class EmptyRetriever:
    def retrieve(self, request: AskRequest, access: list[str]) -> Evidence:
        return Evidence(
            route="lookup",
            machine=request.machine,
            sections=[],
            paths=[],
            facts=[],
            truncated=False,
        )


class RefusingComposer:
    def compose(self, request: AskRequest, evidence: Evidence) -> Answer:
        return Answer(
            status="refused",
            text="No service evidence is available.",
            refusal="no_evidence",
            composer="template",
            latency_ms=0,
        )


app = create_app(
    PostgresRepository(os.getenv("DATABASE_URL", "postgresql://equip@127.0.0.1:5432/equip")),
    EmptyRetriever(),
    RefusingComposer(),
)
