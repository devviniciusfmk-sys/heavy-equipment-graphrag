"""Every question ID with every listed machine, and the list a person reads."""

import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from webdemo.answer_list import measured, rows
from webdemo.server import (
    ROOT,
    allowed_pairs,
    create_demo_app,
    ingest_public,
    machine_list,
    question_list,
)

from equip.ingest import MemoryStore, ingest
from tests.test_web_lockout import CONFIRM, GATED, REFUSAL

QUESTIONS, PARTS = question_list()
PAIRS = allowed_pairs()


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_demo_app())


@pytest.fixture(scope="module")
def store() -> MemoryStore:
    corpus = MemoryStore()
    ingest(corpus, ROOT / "data")
    return corpus


@pytest.mark.parametrize(("model", "serial"), machine_list())
@pytest.mark.parametrize("question_id", list(QUESTIONS))
def test_every_combination(
    client: TestClient, store: MemoryStore, question_id: str, model: str, serial: int
) -> None:
    body = {"question_id": question_id, "machine": {"model": model, "serial": serial}}
    response = client.post("/v1/ask", json=body)
    if (question_id, model, serial) not in PAIRS:
        assert response.status_code == 403
        assert response.json() == {"detail": "This question is not open"}
        assert "facts" not in response.text
        return
    assert response.status_code == 200
    answer: Any = response.json()
    if (question_id, model, serial) in GATED:
        assert {k: v for k, v in answer.items() if k != "latency_ms"} == REFUSAL
        response = client.post("/v1/ask", json={**body, "lockout_confirmed": True})
        assert response.status_code == 200
        answer = response.json()
        assert answer["status"] == "answered" and answer["citations"]
    assert answer["status"] == "answered" or answer["refusal"] == "no_evidence"
    for citation in answer["citations"]:
        section = store.sections[citation["section_id"]]
        assert store.documents[section.document_id].access in ("public", "dealer")
    if answer["status"] == "refused":
        assert "found nothing" in answer["text"]
        assert not answer.get("facts")
    elif question_id in PARTS:
        # A value for a part always comes from this machine's own manuals.
        [fact] = answer["facts"]
        assert model.lower().replace("-", "") in fact["section_id"].replace("-", "")


def test_the_list_has_every_combination(client: TestClient) -> None:
    listed = rows(client)
    assert len(listed) == len(QUESTIONS) * len(machine_list())
    for row in listed:
        pair = (row["question_id"], row["model"], int(row["serial"]))
        if pair in GATED:
            assert row["status"] == "needs_lockout_confirmation"
            assert row["answer"] == CONFIRM
            assert row["document"] == "" and row["section"] == ""
        elif pair in PAIRS:
            assert row["status"] in ("answered", "no_evidence")
            if row["status"] == "answered":
                assert row["answer"] and row["document"] and row["section"]
        else:
            assert row["status"] == "closed"
            assert row["answer"] == "" and row["document"] == "" and row["section"] == ""
    gated = {
        (row["question_id"], row["model"], int(row["serial"]))
        for row in listed
        if row["status"] == "needs_lockout_confirmation"
    }
    assert gated == GATED


DASHED_INTERNAL = """---
id: dashed-internal-note
kind: service_manual
title: Note --- still internal
revision: A
effective: 2026-08-01
access: internal
---

Draft only: swing housing bolt 999 N·m.
"""


def test_internal_front_matter_closes_on_a_whole_line(tmp_path: Path) -> None:
    from equip.ingest.parse import _find_close, _lines

    path = tmp_path / "note.md"
    path.write_text(DASHED_INTERNAL, encoding="utf-8")
    rows = _lines(DASHED_INTERNAL)
    close = _find_close(rows, "note.md")
    assert rows[close] == "---"
    assert "---" in rows[3]
    assert rows[1:close][-1] == "access: internal"


def test_unlisted_files_are_never_read(tmp_path: Path) -> None:
    dest = tmp_path / "data"
    shutil.copytree(ROOT / "data", dest)
    # A header scan would fail to decode these bytes.
    (dest / "manuals/px210/extra.md").write_bytes(b"\xff")
    (dest / "manuals/px210/dealer.md").write_text(
        DASHED_INTERNAL.replace("access: internal", "access: dealer"), encoding="utf-8"
    )
    store = MemoryStore()
    ingest_public(store, dest)
    assert "dashed-internal-note" not in store.documents
    assert len(store.documents) == 13


def test_listed_path_cannot_point_to_a_private_note(tmp_path: Path) -> None:
    dest = tmp_path / "data"
    shutil.copytree(ROOT / "data", dest, ignore=shutil.ignore_patterns("service-a.md"))
    (dest / "manuals/pd90/service-a.md").symlink_to(dest / "manuals/internal/shop-notes.md")
    with pytest.raises(ValueError, match="regular demo file"):
        ingest_public(MemoryStore(), dest)


def test_a_dashed_internal_title_stays_out_of_memory(tmp_path: Path) -> None:
    dest = tmp_path / "data"
    shutil.copytree(ROOT / "data", dest)
    (dest / "manuals" / "px210" / "dashed-note.md").write_text(DASHED_INTERNAL, encoding="utf-8")
    store = MemoryStore()
    ingest_public(store, dest)
    assert "dashed-internal-note" not in store.documents
    assert "internal-shop-notes" not in store.documents
    assert all("999 N·m" not in section.body for section in store.sections.values())


def test_internal_notes_never_enter_memory() -> None:
    public = MemoryStore()
    ingest_public(public, ROOT / "data")
    full = MemoryStore()
    ingest(full, ROOT / "data")
    assert any(document.access == "internal" for document in full.documents.values())
    assert public.documents
    assert all(document.access != "internal" for document in public.documents.values())
    assert "internal-shop-notes" not in public.documents
    assert all("999 N·m" not in section.body for section in public.sections.values())


@pytest.mark.parametrize(
    ("metric", "shown"),
    [
        ("210 N·m.", "210 N·m (155 lb-ft, converted)."),
        ("245 N·m", "245 N·m (181 lb-ft, converted)"),
        ("2400 kPa", "2400 kPa (348 psi, converted)"),
        ("PX-7731-C, serial 5000", "PX-7731-C, serial 5000"),
    ],
)
def test_us_units_are_worked_out_from_the_metric_value(metric: str, shown: str) -> None:
    assert measured(metric) == shown
