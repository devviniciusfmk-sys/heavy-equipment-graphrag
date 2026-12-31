"""The site forwards a bounded JSON body to one local service and nothing else."""

import logging

import httpx2
import pytest
from fastapi.testclient import TestClient
from webdemo.server import app
from webdemo.worker import CLIENT_HEADER

CLIENT = TestClient(app, client=("192.0.2.6", 1234))
URL = "/v1/real"
BODY = b'{"question":"test input only","language":"en"}'


@pytest.mark.parametrize("status", [200, 400, 429, 503])
def test_only_pass_the_body_and_actual_peer(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, status: int
) -> None:
    calls = []

    async def send(
        client: httpx2.AsyncClient, url: str, *, content: bytes, headers: dict[str, str]
    ) -> httpx2.Response:
        calls.append((url, headers, content))
        return httpx2.Response(status, json={"status": "sample"}, headers={"Set-Cookie": "x=1"})

    monkeypatch.setattr(httpx2.AsyncClient, "post", send)
    with caplog.at_level(logging.DEBUG):
        response = CLIENT.post(
            URL,
            content=BODY,
            headers={
                "Content-Type": "application/json",
                CLIENT_HEADER: "192.0.2.99",
                "X-Forwarded-For": "192.0.2.98",
                "Cookie": "id=2",
            },
        )
    assert calls == [
        (
            "http://127.0.0.1:41761/v1/real",
            {"Content-Type": "application/json", CLIENT_HEADER: "192.0.2.6"},
            BODY,
        )
    ]
    assert response.status_code == status
    assert response.json() == {"status": "sample"}
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers
    assert "test input only" not in caplog.text


def test_invalid_requests_stay_local(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(httpx2.AsyncClient, "post")
    assert CLIENT.get(URL).status_code == 405
    assert CLIENT.post(URL + "?extra=1", json={}).status_code == 400
    assert CLIENT.post(URL, content=BODY).status_code == 415
    assert (
        CLIENT.post(
            URL, content=b"x" * 2049, headers={"Content-Type": "application/json"}
        ).status_code
        == 400
    )
    for other in ("/v1/pages", "/v1/fictional"):
        for response in (CLIENT.get(other), CLIENT.post(other, json={})):
            assert response.status_code == 404
            assert response.headers["cache-control"] == "no-store"
            assert response.json() == {"status": "rejected", "reason": "not_found"}


@pytest.mark.parametrize("failure", ["unavailable", "redirect", "html"])
def test_fail_closed_without_a_retry(monkeypatch: pytest.MonkeyPatch, failure: str) -> None:
    calls = []

    async def send(
        client: httpx2.AsyncClient, url: str, *, content: bytes, headers: dict[str, str]
    ) -> httpx2.Response:
        calls.append(url)
        if failure == "unavailable":
            raise httpx2.ConnectError("unavailable")
        if failure == "redirect":
            return httpx2.Response(307, headers={"Location": "https://example.org/"})
        return httpx2.Response(200, text="<html>diagnostic</html>")

    monkeypatch.setattr(httpx2.AsyncClient, "post", send)
    response = CLIENT.post(URL, content=BODY, headers={"Content-Type": "application/json"})
    assert len(calls) == 1
    assert response.status_code == 503
    assert response.json() == {"status": "rejected", "reason": "source_unavailable"}
    assert "location" not in response.headers


def test_worker_rejects_the_site_checkout() -> None:
    from webdemo.server import ROOT
    from webdemo.worker import worker_command

    with pytest.raises(ValueError, match="worker"):
        worker_command(ROOT, "start")


def test_site_worker_selects_peer_quota_and_disables_extra_routes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os

    from webdemo.worker import configure_worker

    assert CLIENT_HEADER == "X-Workshop-Client-IP"
    prefix = "WORKSHOP"
    monkeypatch.setenv(f"{prefix}_MODE", "local")
    monkeypatch.setenv(f"{prefix}_EXTRA_ROUTES", "1")
    configure_worker()
    assert os.environ[f"{prefix}_MODE"] == "proxy"
    assert os.environ[f"{prefix}_EXTRA_ROUTES"] == "0"
