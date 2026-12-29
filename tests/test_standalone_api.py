"""Standalone API regressions. The postgres case uses the CI mini or the full corpus."""

import os
import sys
from unittest.mock import patch
from urllib.parse import quote
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from scripts import api_token
from typer.testing import CliRunner

from equip import cli
from equip.api import standalone
from equip.api.repository import Identity, PostgresRepository
from equip.integration import from_corpus
from equip.retrieval import PostgresRetriever
from equip.schemas import Answer, AskRequest, Machine

QUESTION = "What is the swing motor seal torque?"


def test_standalone_uses_the_configured_graph_and_technician_access(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dsn = "postgresql://127.0.0.1/fixture"
    monkeypatch.setenv("DATABASE_URL", dsn)
    app = standalone.build_app()
    memory, _ = from_corpus()
    tech = Identity(id=uuid4(), role="technician")
    query = AskRequest(question=QUESTION, machine=Machine(model="PX-210", serial=5200))
    with (
        patch.object(PostgresRepository, "authenticate", autospec=True, return_value=tech) as auth,
        patch.object(PostgresRetriever, "retrieve", autospec=True) as retrieve,
        TestClient(app) as client,
    ):
        retrieve.return_value = memory.retrieve(query, tech.access)
        payload = query.model_dump()
        assert client.post("/v1/ask", json=payload).status_code == 401
        retrieve.assert_not_called()
        response = client.post(
            "/v1/ask", json=payload, headers={"Authorization": "Bearer fixture"}
        )
        assert response.status_code == 200
        answer = Answer.model_validate(response.json())
        assert answer.status == "answered" and "245 N·m" in answer.text
        assert any("245 N·m" in c.quote for c in answer.citations)
        assert auth.call_args.args[0].dsn == retrieve.call_args.args[0].dsn == dsn
        assert retrieve.call_args.args[1:] == (query, ["public", "dealer"])


def test_token_command_rejects_terminal_output(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://127.0.0.1/fixture")
    monkeypatch.setattr(sys, "argv", ["api_token", "create"])
    with (
        patch.object(sys.stdout, "isatty", return_value=True),
        patch.object(api_token, "issue") as issue,
        pytest.raises(SystemExit) as error,
    ):
        api_token.main()
    assert error.value.code == 2
    issue.assert_not_called()


@pytest.mark.postgres
def test_equip_ask_with_standalone_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    dsn = os.getenv("DATABASE_URL")
    if not dsn:
        pytest.skip("Set DATABASE_URL to a disposable database with migrations and manuals")

    token = api_token.issue(dsn)
    try:
        monkeypatch.setenv("EQUIP_TOKEN", token)
        # Keep the CLI's actual authorization header. Only the HTTP transport is local.
        with cli.client() as configured:
            headers = {"Authorization": configured.headers["Authorization"]}
        monkeypatch.setattr(cli, "client", lambda: TestClient(standalone.app, headers=headers))
        runner = CliRunner()
        with TestClient(standalone.app) as api:
            assert api.get("/health").status_code == 200
            for serial, expected, other in [
                (4999, "210 N·m", "245 N·m"),
                (5000, "245 N·m", "210 N·m"),
            ]:
                args = ["ask", QUESTION, "--model", "PX-210", "--serial", str(serial), "--json"]
                result = runner.invoke(cli.app, args)
                assert result.exit_code == 0, result.output
                answer = Answer.model_validate_json(result.output)
                assert answer.status == "answered" and answer.safety
                assert expected in answer.text and other not in result.output
                citation = next(c for c in answer.citations if expected in c.quote)
                path = "/v1/sections/" + quote(citation.section_id, safe="")
                source = api.get(path, headers=headers)
                assert source.status_code == 200
                assert citation.quote in source.json()["body"]

            api_token.revoke(dsn, token)
            response = api.post("/v1/ask", json={"question": QUESTION}, headers=headers)
            assert response.status_code == 401
    finally:
        with psycopg.connect(dsn) as conn:
            conn.execute("DELETE FROM api_tokens WHERE token_hash = %s", (api_token.digest(token),))
