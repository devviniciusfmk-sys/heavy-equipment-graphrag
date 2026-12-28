"""PostgreSQL boundary. A request opens a short-lived transaction as needed."""

from typing import Literal, Protocol
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel

from equip.feedback import Decision, Receipt, Submission, TrainingCard


class Identity(BaseModel):
    id: UUID
    role: Literal["technician", "reviewer"]

    @property
    def access(self) -> list[str]:
        return ["public", "dealer", "internal"] if self.role == "reviewer" else ["public", "dealer"]


class Section(BaseModel):
    id: str
    document_id: str
    heading: str
    body: str


class AlreadyReviewed(Exception):
    """A terminal decision already exists."""


class InvalidReference(Exception):
    """A submitted node is missing or has the wrong kind."""


class Repository(Protocol):
    def ping(self) -> bool: ...
    def authenticate(self, digest: str) -> Identity | None: ...
    def section(self, section_id: str, access: list[str]) -> Section | None: ...
    def submit(self, report: Submission) -> Receipt: ...
    def review(self, report_id: UUID, status: Decision, reviewer: UUID) -> Receipt | None: ...
    def card(self, report_id: UUID, access: list[str]) -> TrainingCard | None: ...


class PostgresRepository:
    def __init__(self, dsn: str):
        self.dsn = dsn

    def _connect(self) -> psycopg.Connection[dict[str, object]]:
        return psycopg.connect(self.dsn, connect_timeout=3, row_factory=dict_row)

    def ping(self) -> bool:
        with self._connect() as conn:
            return conn.execute("SELECT 1").fetchone() is not None

    def authenticate(self, digest: str) -> Identity | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, role FROM api_tokens WHERE token_hash = %s AND revoked_at IS NULL",
                (digest,),
            ).fetchone()
            return Identity.model_validate(row) if row else None

    def section(self, section_id: str, access: list[str]) -> Section | None:
        with self._connect() as conn:
            row = conn.execute(
                """SELECT s.id, s.document_id, s.heading, s.body FROM sections s
                   JOIN documents d ON d.id = s.document_id
                   WHERE s.id = %s AND s.status = 'current' AND d.access = ANY(%s)""",
                (section_id, access),
            ).fetchone()
            return Section.model_validate(row) if row else None

    def submit(self, report: Submission) -> Receipt:
        with self._connect() as conn:
            row = conn.execute(
                """INSERT INTO field_reports
                       (model, serial, symptom_id, cause_id, procedure_id, fixed, note)
                   SELECT %s, %s, s.id, c.id, p.id, %s, %s
                   FROM nodes s, nodes c, nodes p
                   WHERE s.id = %s AND s.kind IN ('symptom','fault_code')
                       AND c.id = %s AND c.kind = 'cause' AND p.id = %s AND p.kind = 'procedure'
                   RETURNING id, status, reviewed_by, reviewed_at""",
                (
                    report.model,
                    report.serial,
                    report.fixed,
                    report.note,
                    report.symptom_id,
                    report.cause_id,
                    report.procedure_id,
                ),
            ).fetchone()
            if row is None:
                raise InvalidReference
            return Receipt.model_validate(row)

    def review(self, report_id: UUID, status: Decision, reviewer: UUID) -> Receipt | None:
        with self._connect() as conn:
            row = conn.execute(
                """UPDATE field_reports SET status = %s, reviewed_by = %s, reviewed_at = now()
                   WHERE id = %s AND status = 'pending'
                   RETURNING id, status, reviewed_by, reviewed_at""",
                (status, str(reviewer), report_id),
            ).fetchone()
            if row is not None:
                return Receipt.model_validate(row)
            if conn.execute("SELECT 1 FROM field_reports WHERE id = %s", (report_id,)).fetchone():
                raise AlreadyReviewed
            return None

    def card(self, report_id: UUID, access: list[str]) -> TrainingCard | None:
        with self._connect() as conn:
            row = conn.execute(
                """SELECT r.id, r.model, r.serial, r.symptom_id, r.cause_id, r.procedure_id,
                          array_agg(DISTINCT s.id ORDER BY s.id) AS sources
                   FROM field_reports r JOIN edges e ON e.model = r.model AND e.serials @> r.serial
                     AND ((e.rel = 'INDICATES' AND e.src = r.symptom_id AND e.dst = r.cause_id)
                       OR (e.rel = 'FIXED_BY' AND e.src = r.cause_id AND e.dst = r.procedure_id))
                   JOIN sections s ON s.id = e.section_id AND s.status = 'current'
                   JOIN documents d ON d.id = s.document_id AND d.access = ANY(%s)
                   WHERE r.id = %s AND r.status = 'verified' AND r.fixed
                   GROUP BY r.id HAVING count(DISTINCT e.rel) = 2""",
                (access, report_id),
            ).fetchone()
            return TrainingCard.model_validate(row) if row else None
