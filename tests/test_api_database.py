"""Opt in only with a disposable database containing migrations 001/002 and mini.sql."""

import hashlib
import os
import secrets
from uuid import uuid4

import psycopg
import pytest

from equip.api.repository import AlreadyReviewed, PostgresRepository
from equip.feedback import Submission


@pytest.mark.database
def test_migrated_repository() -> None:
    dsn = os.getenv("EQUIP_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set EQUIP_TEST_DATABASE_URL to a migrated disposable database")
    repo = PostgresRepository(dsn)
    assert repo.ping()
    reviewer_id = uuid4()
    digest = hashlib.sha256(secrets.token_bytes(32)).hexdigest()
    report = Submission(
        model="PX-210",
        serial=5200,
        symptom_id="symptom:slow-swing",
        cause_id="cause:worn-swing-seal",
        procedure_id="procedure:replace-swing-seal",
        fixed=True,
        note="Synthetic observation",
    )
    section_id = "service-manual-px210#swing-motor-seal"
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO api_tokens (id, token_hash, role) VALUES (%s, %s, 'reviewer')",
            (reviewer_id, digest),
        )
        try:
            reviewer = repo.authenticate(digest)
            assert reviewer and reviewer.id == reviewer_id
            assert repo.section(section_id, reviewer.access)
            assert repo.section(section_id, ["public"]) is None
            receipt = repo.submit(report)
            try:
                assert (
                    receipt.status == "pending" and repo.card(receipt.id, reviewer.access) is None
                )
                reviewed = repo.review(receipt.id, "verified", reviewer_id)
                assert (
                    reviewed and reviewed.reviewed_by == str(reviewer_id) and reviewed.reviewed_at
                )
                with pytest.raises(AlreadyReviewed):
                    repo.review(receipt.id, "rejected", reviewer_id)
                card = repo.card(receipt.id, reviewer.access)
                assert card and card.sources == [section_id]
                assert repo.card(receipt.id, ["public"]) is None
            finally:
                conn.execute("DELETE FROM field_reports WHERE id = %s", (receipt.id,))
            conn.execute("UPDATE api_tokens SET revoked_at = now() WHERE id = %s", (reviewer_id,))
            assert repo.authenticate(digest) is None
        finally:
            conn.execute("DELETE FROM api_tokens WHERE id = %s", (reviewer_id,))
