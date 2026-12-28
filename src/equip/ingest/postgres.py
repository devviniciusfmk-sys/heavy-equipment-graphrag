"""Synchronize the synthetic corpus with the frozen PostgreSQL schema."""

from __future__ import annotations

from dataclasses import asdict
from typing import cast

from psycopg import Connection, Cursor
from psycopg.types.json import Jsonb

from equip.ingest.model import Graph

type EdgeKey = tuple[str, str, str, str, str, str]

_DOCUMENTS = """
INSERT INTO documents AS d (id, kind, title, revision, effective, access)
VALUES (%s, %s, %s, %s, %s::date, %s)
ON CONFLICT (id) DO UPDATE SET (kind, title, revision, effective, access) =
    (EXCLUDED.kind, EXCLUDED.title, EXCLUDED.revision, EXCLUDED.effective, EXCLUDED.access)
WHERE (d.kind, d.title, d.revision, d.effective, d.access) IS DISTINCT FROM
    (EXCLUDED.kind, EXCLUDED.title, EXCLUDED.revision, EXCLUDED.effective, EXCLUDED.access)
"""

_SECTIONS = """
INSERT INTO sections AS s (id, document_id, heading, body, status, models)
VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (id) DO UPDATE SET
    (document_id, heading, body, status, models) =
        (EXCLUDED.document_id, EXCLUDED.heading, EXCLUDED.body, EXCLUDED.status, EXCLUDED.models),
    embedding = CASE WHEN (s.heading, s.body) IS DISTINCT FROM (EXCLUDED.heading, EXCLUDED.body)
                     THEN NULL ELSE s.embedding END
WHERE (s.document_id, s.heading, s.body, s.status, s.models) IS DISTINCT FROM
    (EXCLUDED.document_id, EXCLUDED.heading, EXCLUDED.body, EXCLUDED.status, EXCLUDED.models)
"""

_NODES = """
INSERT INTO nodes AS n (id, kind, name, aliases, props) VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (id) DO UPDATE SET (kind, name, aliases, props) =
    (EXCLUDED.kind, EXCLUDED.name, EXCLUDED.aliases, EXCLUDED.props)
WHERE (n.kind, n.name, n.aliases, n.props) IS DISTINCT FROM
    (EXCLUDED.kind, EXCLUDED.name, EXCLUDED.aliases, EXCLUDED.props)
"""

_REPORTS = """
INSERT INTO field_reports
    (id, model, serial, symptom_id, cause_id, procedure_id, fixed, note,
     status, reviewed_by, reviewed_at)
VALUES (%s::uuid, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::timestamptz)
ON CONFLICT (id) DO NOTHING
"""


class PostgresStore:
    """Replace the manual corpus atomically and keep application-owned field reports."""

    def __init__(self, connection: Connection[tuple[object, ...]]) -> None:
        self.connection = connection

    def replace_with(self, graph: Graph) -> None:
        with self.connection.transaction(), self.connection.cursor() as cursor:
            # Readers can see the previous committed graph while reloads and writes serialize.
            cursor.execute(
                "LOCK TABLE documents, sections, nodes, edges, field_reports "
                "IN SHARE ROW EXCLUSIVE MODE"
            )
            cursor.executemany(
                _DOCUMENTS,
                [
                    (d.id, d.kind, d.title, d.revision, d.effective, d.access)
                    for d in graph.documents
                ],
            )
            cursor.executemany(
                _SECTIONS,
                [
                    (s.id, s.document_id, s.heading, s.body, s.status, list(s.models))
                    for s in graph.sections
                ],
            )
            cursor.executemany(
                _NODES,
                [
                    (n.id, n.kind, n.name, list(n.aliases), Jsonb(asdict(n.spec) if n.spec else {}))
                    for n in graph.nodes
                ],
            )
            _sync_edges(cursor, graph)
            _prune(cursor, graph)
            # Seed only missing reports. An application's review wins over the seed file.
            cursor.executemany(
                _REPORTS,
                [
                    (
                        r.id,
                        r.model,
                        r.serial,
                        r.symptom_id,
                        r.cause_id,
                        r.procedure_id,
                        r.fixed,
                        r.note,
                        r.status,
                        r.reviewed_by,
                        r.reviewed_at,
                    )
                    for r in graph.field_reports
                ],
            )


def _sync_edges(cursor: Cursor[tuple[object, ...]], graph: Graph) -> None:
    cursor.execute("""
        SELECT e.id, e.src, e.rel, e.dst, e.model, e.serials::text, e.section_id
        FROM edges AS e
        JOIN sections AS s ON s.id = e.section_id
        JOIN documents AS d ON d.id = s.document_id
        WHERE d.kind <> 'field_report'
    """)
    current: dict[EdgeKey, int] = {}
    for edge_id, *key in cursor.fetchall():
        current[cast(EdgeKey, tuple(key))] = cast(int, edge_id)
    desired = dict.fromkeys(edge.key() for edge in graph.edges)
    removed = [edge_id for key, edge_id in current.items() if key not in desired]
    if removed:
        cursor.execute("DELETE FROM edges WHERE id = ANY(%s::bigint[])", (removed,))
    added = [key for key in desired if key not in current]
    if added:
        cursor.executemany(
            """INSERT INTO edges (src, rel, dst, model, serials, section_id)
               VALUES (%s, %s, %s, %s, %s::int4range, %s)""",
            added,
        )


def _prune(cursor: Cursor[tuple[object, ...]], graph: Graph) -> None:
    cursor.execute(
        """
        DELETE FROM sections AS s USING documents AS d
        WHERE s.document_id = d.id AND d.kind <> 'field_report'
          AND NOT (s.id = ANY(%s::text[]))
    """,
        ([section.id for section in graph.sections],),
    )
    cursor.execute(
        """
        DELETE FROM documents WHERE kind <> 'field_report' AND NOT (id = ANY(%s::text[]))
    """,
        ([document.id for document in graph.documents],),
    )
    cursor.execute(
        """
        DELETE FROM nodes AS n
        WHERE NOT (n.id = ANY(%s::text[]))
          AND NOT EXISTS (SELECT 1 FROM edges AS e WHERE n.id IN (e.src, e.dst))
          AND NOT EXISTS (
              SELECT 1 FROM field_reports AS r
              WHERE n.id IN (r.symptom_id, r.cause_id, r.procedure_id)
          )
    """,
        ([node.id for node in graph.nodes],),
    )
