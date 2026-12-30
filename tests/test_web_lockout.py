"""The lockout declaration: six pairs wait for it, every other pair answers as before."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from webdemo.server import allowed_pairs, create_demo_app, question_list

# (question, model, serial). Written out: the server does not get to choose the list.
GATED = {
    ("slow-swing", "PX-210", 4200),
    ("slow-swing", "PX-210", 5200),
    ("cooling-tool", "PX-210", 4200),
    ("cooling-tool", "PX-210", 5200),
    ("track-tension", "PD-90", 7999),
    ("track-tension", "PD-90", 8210),
}
CONFIRM = "Confirm that the machine is shut down, locked out and depressurised, then ask again"
# The whole refusal, latency apart: no value, source, path, name or fact.
REFUSAL: dict[str, Any] = {
    "status": "refused",
    "text": CONFIRM,
    "safety": [],
    "citations": [],
    "paths": [],
    "confidence": None,
    "confidence_reasons": [],
    "refusal": "needs_lockout_confirmation",
    "composer": "template",
    "names": {},
    "facts": None,
}
# What only the confirmed answer of each pair may state.
STATED = {
    ("slow-swing", "PX-210", 4200): ("210 N·m", "PX-7731-C"),
    ("slow-swing", "PX-210", 5200): ("245 N·m", "PX-7731-C"),
    ("cooling-tool", "PX-210", 4200): ("coolant tester", "100 kPa"),
    ("cooling-tool", "PX-210", 5200): ("coolant tester", "100 kPa"),
    ("track-tension", "PD-90", 7999): ("2800 kPa", "PD-1507"),
    ("track-tension", "PD-90", 8210): ("3100 kPa", "PD-1507"),
}


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_demo_app(rate_limit=0))


def body(pair: tuple[str, str, int | None], **extra: Any) -> dict[str, Any]:
    question_id, model, serial = pair
    return {"question_id": question_id, "machine": {"model": model, "serial": serial}, **extra}


def said(client: TestClient, request: dict[str, Any]) -> dict[str, Any]:
    response = client.post("/v1/ask", json=request)
    assert response.status_code == 200, response.text
    answer: dict[str, Any] = response.json()
    assert isinstance(answer.pop("latency_ms"), int)
    return answer


@pytest.mark.parametrize("pair", sorted(GATED), ids=str)
def test_a_gated_pair_waits_for_the_declaration(
    client: TestClient, pair: tuple[str, str, int]
) -> None:
    assert said(client, body(pair)) == REFUSAL
    assert said(client, body(pair, lockout_confirmed=False)) == REFUSAL
    answer = said(client, body(pair, lockout_confirmed=True))
    assert answer["status"] == "answered" and answer["refusal"] is None
    assert answer["citations"] and answer["paths"]
    assert answer["safety"] == ["Safety: hydraulic lockout."]
    for expected in STATED[pair]:
        assert expected in answer["text"]


@pytest.mark.parametrize("pair", sorted(GATED), ids=str)
def test_the_declaration_counts_for_one_request_only(
    client: TestClient, pair: tuple[str, str, int]
) -> None:
    assert said(client, body(pair, lockout_confirmed=True))["status"] == "answered"
    assert said(client, body(pair)) == REFUSAL


def test_no_other_open_pair_asks_for_the_declaration(client: TestClient) -> None:
    pairs = allowed_pairs()
    assert GATED <= pairs
    for pair in sorted(pairs - GATED):
        plain = said(client, body(pair))
        assert plain["refusal"] != "needs_lockout_confirmation", pair
        assert said(client, body(pair, lockout_confirmed=False)) == plain, pair
        assert said(client, body(pair, lockout_confirmed=True)) == plain, pair


@pytest.mark.parametrize(
    "value", ["true", "false", "True", "yes", "on", "", 1, 0, 1.0, None, [True], {"value": True}]
)
@pytest.mark.parametrize(
    "pair", [("slow-swing", "PX-210", 5200), ("swing-seal", "PX-210", 4200)], ids=str
)
def test_only_a_real_boolean_is_a_declaration(
    client: TestClient, pair: tuple[str, str, int], value: object
) -> None:
    response = client.post("/v1/ask", json=body(pair, lockout_confirmed=value))
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert [error["loc"] for error in detail] == [["body", "lockout_confirmed"]]
    assert all(set(error) == {"loc", "msg"} for error in detail)
    assert CONFIRM not in response.text


@pytest.mark.parametrize("confirmed", [False, True])
@pytest.mark.parametrize(
    "extra",
    [
        {"question": "Which part is it? The engine is still running."},
        {"text": "The engine is still running."},
        {"note": "The engine is still running."},
        {"clearance": ["internal"]},
        {"mode": "text"},
    ],
    ids=lambda extra: next(iter(extra)),
)
def test_the_declaration_does_not_open_a_text_field(
    client: TestClient, extra: dict[str, Any], confirmed: bool
) -> None:
    pair = ("slow-swing", "PX-210", 5200)
    response = client.post("/v1/ask", json=body(pair, lockout_confirmed=confirmed, **extra))
    assert response.status_code == 422
    assert "running" not in response.text and "internal" not in response.text


@pytest.mark.parametrize("confirmed", [False, True])
@pytest.mark.parametrize(
    "pair",
    [
        ("slow-swing", "PD-90", 8210),
        ("slow-swing", "PX-210", 5201),
        ("slow-swing", "PX-210", None),
        ("cooling-tool", "PL-150", 2600),
        ("track-tension", "PX-210", 5200),
        ("track-tension", "PD-90", None),
        ("Slow-Swing", "PX-210", 5200),
    ],
    ids=str,
)
def test_the_declaration_does_not_widen_the_open_pairs(
    client: TestClient, pair: tuple[str, str, int | None], confirmed: bool
) -> None:
    assert pair[0] in question_list()[0] or pair[0] == "Slow-Swing"
    response = client.post("/v1/ask", json=body(pair, lockout_confirmed=confirmed))
    assert response.status_code == 403
    assert response.json() == {"detail": "This question is not open"}
