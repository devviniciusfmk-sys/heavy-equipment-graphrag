"""What the demo must hold once it is public: rate limit, closed questions and a path prefix."""

import re
import socket
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from typing import Any

import pytest
import uvicorn
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
from webdemo import limit
from webdemo.record import load_catalog
from webdemo.server import app, create_demo_app

QUESTIONS = load_catalog()["questions"]
PRESET = QUESTIONS[0]["id"]
MACHINE = {"model": "PX-210", "serial": 5200}


def behind_proxy(address: str) -> TestClient:
    """The real app as uvicorn serves it: forwarded addresses are believed from 127.0.0.1 only."""
    wrapped: Any = ProxyHeadersMiddleware(app, trusted_hosts="127.0.0.1")  # type: ignore[arg-type]
    return TestClient(wrapped, client=(address, 5000))


def status(client: TestClient, forwarded: str | None = None) -> int:
    headers = {"x-forwarded-for": forwarded} if forwarded else {}
    return client.get("/v1/sections/none", headers=headers).status_code


def test_sixty_a_minute_then_429_with_retry_after() -> None:
    client = behind_proxy("203.0.113.1")
    assert [status(client) for _ in range(60)] == [404] * 60
    over = client.post("/v1/ask", json={"question_id": PRESET, "machine": MACHINE})
    assert over.status_code == 429
    assert 1 <= int(over.headers["retry-after"]) <= 60
    assert client.get("/").status_code == 200
    assert status(behind_proxy("203.0.113.2")) == 404


def test_forged_forwarded_for_does_not_escape_the_limit() -> None:
    client = behind_proxy("203.0.113.3")
    codes = [status(client, f"198.51.100.{i}") for i in range(61)]
    assert codes == [404] * 60 + [429]


def test_the_local_proxy_is_believed() -> None:
    proxy = behind_proxy("127.0.0.1")
    assert [status(proxy, "198.51.100.200") for _ in range(61)][-1] == 429
    assert status(proxy, "198.51.100.201") == 404


def test_the_window_slides_and_memory_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [0.0]
    limiter = limit.RateLimit(app, limit=2, clock=lambda: now[0])
    assert [limiter.wait("a"), limiter.wait("a"), limiter.wait("a")] == [0, 0, 60]
    now[0] = 59.5
    assert limiter.wait("a") == 1
    now[0] = 60.0
    assert limiter.wait("a") == 0
    monkeypatch.setattr(limit, "MAX_CLIENTS", 3)
    for address in "bcdefg":
        limiter.wait(address)
    assert list(limiter.clients) == ["e", "f", "g"]


PREFIX = "/graphrag"


@pytest.mark.parametrize("root_path", ["", PREFIX])
def test_the_limit_holds_with_and_without_a_root_path(root_path: str) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    limited = create_demo_app(rate_limit=60)
    config = uvicorn.Config(limited, port=port, root_path=root_path, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    codes = []
    for _ in range(70):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/sections/none")
        except urllib.error.HTTPError as error:
            codes.append(error.code)
    server.should_exit = True
    thread.join()
    assert codes == [404] * 60 + [429] * 10


@pytest.fixture
def proxied() -> Iterator[str]:
    """A proxy that serves the demo under /graphrag/ and strips the prefix, and nothing else."""
    inner = create_demo_app()

    async def strip(scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            if not scope["path"].startswith(PREFIX + "/"):
                await send({"type": "http.response.start", "status": 404, "headers": []})
                await send({"type": "http.response.body", "body": b""})
                return
            path = scope["path"].removeprefix(PREFIX)
            scope = {**scope, "path": path, "raw_path": scope["raw_path"][len(PREFIX) :]}
        await inner(scope, receive, send)

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(strip, port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}{PREFIX}/"
    server.should_exit = True
    thread.join()


def test_every_page_works_under_a_prefix(proxied: str) -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
        )
        # A Brazilian browser with no ?lang= follows the browser language.
        page = browser.new_page(locale="pt-BR")
        requests: list[str] = []
        failed: list[str] = []
        page.on("request", lambda r: requests.append(r.url))
        page.on("response", lambda r: failed.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        for path in ("", "how.html", "evaluation.html", "machine3d/"):
            page.goto(proxied + path)
            if path:
                page.wait_for_load_state("networkidle")
            else:
                # The film can keep streaming after the first answer is ready.
                page.wait_for_selector("#result article .source")
            assert page.get_attribute("html", "lang") == "pt-BR"
            assert page.locator('meta[name="google"][content="notranslate"]').count() == 1
        page.goto(proxied)
        page.wait_for_selector("#result article .source")
        assert page.text_content(".tag.mode") == "Ao vivo"
        page.click("a.machine3d")
        page.wait_for_selector("#stage[data-ready]")
        page.click('#parts [data-key="slew-bearing"]')
        page.click('[data-serial="5200"]')
        page.wait_for_selector('#panel[data-state="value"]')
        assert "rev." in page.inner_text("#panel")
        assert all(url.startswith((proxied, "data:", "blob:")) for url in requests)
        assert not failed
        page.goto(proxied + "machine3d")
        assert page.url == proxied + "machine3d/"
        browser.close()


def test_no_internal_id_on_the_3d_screen(proxied: str) -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
        )
        page = browser.new_page()
        page.goto(proxied + "machine3d/")
        page.wait_for_selector("#stage[data-ready]")
        keys = page.eval_on_selector_all("#parts [data-key]", "all => all.map(b => b.dataset.key)")
        for serial in (4200, 5200):
            page.click(f'[data-serial="{serial}"]')
            for key in keys:
                page.click(f'#parts [data-key="{key}"]')
                page.wait_for_selector('#panel[data-state="value"]')
                text = page.inner_text("body")
                assert "lb-ft, converted" in text and "WARNING" in text
                assert not re.search(r"\b(spec|fault|cause|procedure):\S|[a-z0-9]-[a-z0-9]+#", text)
        browser.close()
