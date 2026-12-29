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


def _post_raw(client: TestClient, body: str) -> httpx2.Response:
    return client.post(
        "/v1/ask",
        content=body.encode(),
        headers=AUTH | {"Content-Type": "application/json"},
    )


def _raw_body(kind: str, token: str) -> str:
    question = QUESTION
    if kind == "number":
        return f'{{"question":"{question}","machine_model":"PX-210","serial_number":{token}}}'
    if kind == "machine":
        return f'{{"question":"{question}","machine":{{"model":"PX-210","serial":{token}}}}}'
    return (
        f'{{"question":"{question}","machine":{{"model":"PX-210","serial":4999}},'
        f'"serial_number":{token}}}'
    )


def _assert_rejected(response: httpx2.Response, seen: dict[str, AskRequest]) -> None:
    assert response.status_code == 422
    payload = response.json()
    text = response.text
    assert "Infinity" not in text and "NaN" not in text
    detail = payload["detail"]
    assert isinstance(detail, list) and detail
    assert all({"loc", "msg", "type"} <= set(item) for item in detail)
    assert "request" not in seen


@pytest.mark.parametrize("kind", ["number", "machine", "paired"])
@pytest.mark.parametrize("token", ["1e309", "-1e309"])
def test_raw_nonfinite_serial_is_rejected(
    ask: tuple[TestClient, dict[str, AskRequest]],
    kind: str,
    token: str,
) -> None:
    client, seen = ask
    _assert_rejected(_post_raw(client, _raw_body(kind, token)), seen)


@pytest.mark.parametrize("token", ["NaN", "Infinity"])
def test_raw_nan_and_infinity_literals_are_rejected(
    ask: tuple[TestClient, dict[str, AskRequest]],
    token: str,
) -> None:
    client, seen = ask
    _assert_rejected(_post_raw(client, _raw_body("number", token)), seen)


@pytest.mark.parametrize("kind", ["number", "machine"])
@pytest.mark.parametrize(
    ("token", "kept", "status"),
    [
        ("4999", 4999, 200),
        ('"5200"', 5200, 200),
        ("2147483647", 2147483647, 200),
        ("2147483648", None, 422),
        ("1e308", None, 422),
    ],
)
def test_raw_serial_controls(
    ask: tuple[TestClient, dict[str, AskRequest]],
    kind: str,
    token: str,
    kept: int | None,
    status: int,
) -> None:
    client, seen = ask
    response = _post_raw(client, _raw_body(kind, token))
    assert response.status_code == status
    if status == 422:
        _assert_rejected(response, seen)
        return
    assert response.json()["status"] == "answered"
    assert seen["request"].machine.serial == kept


def test_raw_nonfinite_question_is_rejected(
    ask: tuple[TestClient, dict[str, AskRequest]],
) -> None:
    client, seen = ask
    body = '{"question":1e309,"machine_model":"PX-210","serial_number":4999}'
    _assert_rejected(_post_raw(client, body), seen)


def test_raw_nan_mode_is_rejected(ask: tuple[TestClient, dict[str, AskRequest]]) -> None:
    client, seen = ask
    body = f'{{"question":"{QUESTION}","machine_model":"PX-210","mode":NaN}}'
    _assert_rejected(_post_raw(client, body), seen)


def test_raw_machine_serial_keeps_precedence(
    ask: tuple[TestClient, dict[str, AskRequest]],
) -> None:
    client, seen = ask
    response = _post_raw(client, _raw_body("paired", '"5200"'))
    assert response.status_code == 200
    assert seen["request"].machine.serial == 4999
    assert "210 N·m" in response.json()["text"]
    assert "245 N·m" not in response.json()["text"]
