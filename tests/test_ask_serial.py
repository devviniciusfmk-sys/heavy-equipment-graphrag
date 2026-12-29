"""One serial rule for serial_number and machine.serial on POST /v1/ask."""

from collections.abc import Callable, Iterator
from unittest.mock import patch
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient

from equip.api import standalone
from equip.api.repository import Identity, PostgresRepository
from equip.integration import from_corpus
from equip.retrieval import PostgresRetriever
from equip.schemas import Answer, AskRequest, Evidence

QUESTION = "What is the swing motor seal torque?"
AUTH = {"Authorization": "Bearer fixture"}


@pytest.fixture
def ask(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[TestClient, dict[str, AskRequest]]]:
    monkeypatch.setenv("DATABASE_URL", "postgresql://127.0.0.1/fixture")
    app = standalone.build_app()
    memory, _composer = from_corpus()
    tech = Identity(id=uuid4(), role="technician")
    seen: dict[str, AskRequest] = {}

    def retrieve(self: PostgresRetriever, request: AskRequest, access: list[str]) -> Evidence:
        seen["request"] = request
        return memory.retrieve(request, access)

    with (
        patch.object(PostgresRepository, "authenticate", autospec=True, return_value=tech),
        patch.object(PostgresRetriever, "retrieve", autospec=True, side_effect=retrieve),
        TestClient(app) as client,
    ):
        yield client, seen


def _by_number(client: TestClient, serial: object) -> httpx2.Response:
    return client.post(
        "/v1/ask",
        json={"question": QUESTION, "machine_model": "PX-210", "serial_number": serial},
        headers=AUTH,
    )


def _by_machine(client: TestClient, serial: object) -> httpx2.Response:
    return client.post(
        "/v1/ask",
        json={"question": QUESTION, "machine": {"model": "PX-210", "serial": serial}},
        headers=AUTH,
    )


@pytest.mark.parametrize("send", [_by_number, _by_machine])
@pytest.mark.parametrize("serial", [4999.9, True, False, [], {}, 0, -1])
def test_invalid_serial_is_rejected(
    ask: tuple[TestClient, dict[str, AskRequest]],
    send: Callable[[TestClient, object], httpx2.Response],
    serial: object,
) -> None:
    client, seen = ask
    response = send(client, serial)
    assert response.status_code == 422
    assert "request" not in seen


@pytest.mark.parametrize(
    ("serial", "kept", "torque"),
    [(4999, 4999, "210 N·m"), ("5200", 5200, "245 N·m")],
)
@pytest.mark.parametrize("send", [_by_number, _by_machine])
def test_positive_serial_is_preserved(
    ask: tuple[TestClient, dict[str, AskRequest]],
    send: Callable[[TestClient, object], httpx2.Response],
    serial: object,
    kept: int,
    torque: str,
) -> None:
    client, seen = ask
    response = send(client, serial)
    assert response.status_code == 200
    answer = Answer.model_validate(response.json())
    assert answer.status == "answered" and torque in answer.text
    assert seen["request"].machine.model == "PX-210"
    assert seen["request"].machine.serial == kept


@pytest.mark.parametrize("send", [_by_number, _by_machine])
@pytest.mark.parametrize(
    "serial",
    [2147483648, 2**63, 10**30, "٥٢٠٠", "５２００", "²"],
)
def test_oversized_or_non_ascii_serial_is_rejected(
    ask: tuple[TestClient, dict[str, AskRequest]],
    send: Callable[[TestClient, object], httpx2.Response],
    serial: object,
) -> None:
    client, seen = ask
    response = send(client, serial)
    assert response.status_code == 422
    assert "request" not in seen


@pytest.mark.parametrize("send", [_by_number, _by_machine])
def test_largest_postgres_integer_is_accepted(
    ask: tuple[TestClient, dict[str, AskRequest]],
    send: Callable[[TestClient, object], httpx2.Response],
) -> None:
    client, seen = ask
    response = send(client, 2147483647)
    assert response.status_code == 200
    assert seen["request"].machine.model == "PX-210"
    assert seen["request"].machine.serial == 2147483647


@pytest.mark.parametrize(
    "serial_number",
    [2147483648, 2**63, 10**30, "٥٢٠٠", "５２００", "²", 4999.9, True],
)
def test_invalid_alternate_serial_is_rejected_beside_a_valid_one(
    ask: tuple[TestClient, dict[str, AskRequest]],
    serial_number: object,
) -> None:
    client, seen = ask
    response = client.post(
        "/v1/ask",
        json={
            "question": QUESTION,
            "machine": {"model": "PX-210", "serial": 4999},
            "serial_number": serial_number,
        },
        headers=AUTH,
    )
    assert response.status_code == 422
    assert "request" not in seen


def test_machine_serial_takes_precedence_over_serial_number(
    ask: tuple[TestClient, dict[str, AskRequest]],
) -> None:
    client, seen = ask
    response = client.post(
        "/v1/ask",
        json={
            "question": QUESTION,
            "machine_model": "PX-210",
            "machine": {"model": "PX-210", "serial": 4999},
            "serial_number": "5200",
        },
        headers=AUTH,
    )
    assert response.status_code == 200
    assert seen["request"].machine.serial == 4999
    assert "210 N·m" in response.json()["text"]
    assert "245 N·m" not in response.json()["text"]
