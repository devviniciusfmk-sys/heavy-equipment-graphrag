"""Offline adapter checks and an opt-in test against the frozen SQL migration."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from equip.ingest import PostgresStore, ingest, load_graph

_MIGRATION = Path(__file__).resolve().parents[2] / "migrations" / "001_init.sql"


def test_store_keeps_known_edge_ids_and_removes_stale_edges(tiny_data: Path) -> None:
    graph = load_graph(tiny_data)
    connection = MagicMock(spec=psycopg.Connection)
    tx = connection.transaction.return_value
    cursor = connection.cursor.return_value.__enter__.return_value
    unchanged = graph.edges[0].key()
    cursor.fetchall.return_value = [(10, *unchanged), (11, *unchanged[:-1], "old#section")]

    PostgresStore(connection).replace_with(graph)

    connection.transaction.assert_called_once_with()
    tx.__enter__.assert_called_once_with()
    tx.__exit__.assert_called_once_with(None, None, None)
    deletes = [
        call for call in cursor.execute.call_args_list if "DELETE FROM edges" in call.args[0]
    ]
    assert [call.args[1] for call in deletes] == [([11],)]
    inserts = [
        call for call in cursor.executemany.call_args_list if "INSERT INTO edges" in call.args[0]
    ]
    assert len(inserts) == 1
    assert set(inserts[0].args[1]) == {edge.key() for edge in graph.edges} - {unchanged}


def test_store_propagates_failure_to_transaction(tiny_data: Path) -> None:
    connection = MagicMock(spec=psycopg.Connection)
    tx = connection.transaction.return_value
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.executemany.side_effect = psycopg.IntegrityError("fixture failure")

    with pytest.raises(psycopg.IntegrityError):
        PostgresStore(connection).replace_with(load_graph(tiny_data))

    error_type, error, _ = tx.__exit__.call_args.args
    assert error_type is psycopg.IntegrityError
    assert str(error) == "fixture failure"


@pytest.mark.postgres
def test_postgres_ingest_reloads_prunes_and_rolls_back(tiny_data: Path) -> None:
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        pytest.skip("DATABASE_URL is absent")

    schema = sql.Identifier(f"test_equip_ingest_{uuid4().hex}")
    with psycopg.connect(dsn) as connection, connection.transaction(force_rollback=True):
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        connection.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(schema))
        connection.execute(_MIGRATION.read_text(encoding="utf-8"))
        store = PostgresStore(connection)
        graph = ingest(store, tiny_data)

        def snapshot() -> tuple[list[tuple[object, ...]], ...]:
            return (
                connection.execute("SELECT * FROM documents ORDER BY id").fetchall(),
                connection.execute("SELECT * FROM sections ORDER BY id").fetchall(),
                connection.execute("SELECT * FROM nodes ORDER BY id").fetchall(),
                connection.execute("SELECT * FROM edges ORDER BY id").fetchall(),
                connection.execute("SELECT * FROM field_reports ORDER BY id").fetchall(),
            )

        before = snapshot()
        assert len(before[3]) == len(graph.edges) > 0
        assert any(row[8] == "verified" for row in before[4])
        ingest(store, tiny_data)
        assert snapshot() == before

        bad_edge = replace(graph.edges[0], dst="cause:missing")
        changed_doc = replace(graph.documents[0], title="Temporary title")
        bad = replace(
            graph, documents=(changed_doc, *graph.documents[1:]), edges=(bad_edge, *graph.edges)
        )
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            store.replace_with(bad)
        assert snapshot() == before

        connection.execute("UPDATE field_reports SET note = 'changed in the app'")
        (tiny_data / "manuals" / "pl150" / "service-b.md").unlink()
        ingest(store, tiny_data)
        after = snapshot()
        assert "service-manual-pl150" not in {row[0] for row in after[0]}
        assert "service-manual-pl150" not in {row[1] for row in after[1]}
        assert "service-manual-pl150#return-filter" not in {row[6] for row in after[3]}
        assert len(after[3]) < len(before[3])
        assert after[3] and {row[0] for row in after[3]} < {row[0] for row in before[3]}
        assert connection.execute("SELECT note FROM field_reports").fetchone() == (
            "changed in the app",
        )


def test_cli_writes_only_when_requested(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from equip.ingest.__main__ import main

    data = Path(__file__).resolve().parents[2] / "data"
    connect = MagicMock()
    monkeypatch.setattr("equip.ingest.__main__.psycopg.connect", connect)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert main(["ingest", str(data)]) == 0
    assert main(["ingest", "--write-postgres", str(data)]) == 1
    assert "Set DATABASE_URL" in capsys.readouterr().err
    connect.assert_not_called()

    monkeypatch.setenv("DATABASE_URL", "dbname=ingest_test")
    assert main(["ingest", "--write-postgres", str(data)]) == 0
    connect.assert_called_once_with("dbname=ingest_test")
    connection = connect.return_value.__enter__.return_value
    connection.transaction.assert_called_once_with()
