"""Page states, layout and the 3D model in a browser. Needs Playwright; skipped without it."""

import glob
import json
import mimetypes
import os
import runpy
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import uvicorn

WEB = Path(__file__).resolve().parents[1] / "web"
ORIGIN = "http://machine3d.test"

SERVE = Path(__file__).parent / "fixtures" / "machine3d" / "serve.py"
SHELLS = glob.glob(os.path.expanduser(
    "~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell"))
LAUNCH: dict[str, Any] = {
    "executable_path": SHELLS[0] if SHELLS else None,
    "args": ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
}


@pytest.fixture(scope="module")
def sync_api() -> Any:
    return pytest.importorskip("playwright.sync_api")


@pytest.mark.parametrize(
    ("status", "state", "text"),
    [
        (403, "closed", "This question is not open."),
        (503, "offline", "API unavailable."),
    ],
)
def test_closed_question_is_not_an_outage(sync_api: Any, status: int, state: str, text: str) -> None:
    def serve(route: Any) -> None:
        path = route.request.url.removeprefix(ORIGIN).split("?")[0]
        if path == "/v1/ask":
            route.fulfill(status=status, json={"detail": "no"})
            return
        file = WEB / path.lstrip("/")
        file = file / "index.html" if file.is_dir() else file
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        # No recording here: the site now ships one, and it has its own tests below.
        if path == "/data/recorded3d.json" or not file.is_file():
            route.fulfill(status=404, body="")
            return
        route.fulfill(body=file.read_bytes(), content_type=kind)

    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(**LAUNCH)
        page = browser.new_page()
        page.route(f"{ORIGIN}/**", serve)
        page.goto(f"{ORIGIN}/machine3d/")
        page.click('#parts [data-key="swing-motor-seal"]')
        page.wait_for_selector(f'#panel[data-state="{state}"]')
        assert page.inner_text("#panel") == text
        assert page.locator("#panel .value").count() == 0
        browser.close()


BOXES = """() => {
  const stage = document.getElementById('stage'), box = stage.getBoundingClientRect()
  const [, y, , height] = stage.dataset.outline.split(' ').map(Number)
  const all = [...stage.querySelectorAll('button')].map(b => b.getBoundingClientRect())
  const hit = (a, b) => a.left < b.right - .5 && b.left < a.right - .5 &&
    a.top < b.bottom - .5 && b.top < a.bottom - .5
  return {
    overlaps: all.filter((a, i) => all.slice(i + 1).some(b => hit(a, b))).length,
    onMachine: all.filter(a => a.top - box.top < y + height && a.bottom - box.top > y).length,
    outside: all.filter(a => a.left < box.left - .5 || a.right > box.right + .5).length,
    bottom: box.bottom
  }
}"""


@pytest.fixture(scope="module")
def url() -> Iterator[str]:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    app = runpy.run_path(str(SERVE))["create_test_app"]()
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{sock.getsockname()[1]}/machine3d/"
    server.should_exit = True
    thread.join()


@pytest.mark.parametrize("width,height", [(1366, 768), (360, 800)])
def test_machine_markers_and_value(sync_api: Any, url: str, width: int, height: int) -> None:
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(**LAUNCH)
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(url)
        page.wait_for_selector("#stage[data-ready]", timeout=20000)
        assert page.evaluate(BOXES)["bottom"] <= height

        if width == 360:
            page.click("#picker > summary")
        page.click("#parts [data-key=swing-motor-seal]")
        page.click('[data-serial="5200"]')
        page.wait_for_selector("#panel[data-state=value]")
        assert "serial 5200" in page.inner_text("#panel-title").lower()
        assert "Safety" in page.text_content("#status")
        order = page.eval_on_selector_all("#panel > *", "n => n.slice(0, 3).map(e => e.className)")
        assert order == ["testdata", "safety", "value"]
        if width == 1366:
            assert page.locator(".value").bounding_box()["y"] < height - 50
        else:
            assert not page.evaluate("picker.open")

        page.wait_for_selector("#stage[data-view=part]", timeout=20000)
        page.click(".whole")
        page.wait_for_selector("#stage[data-view=whole]")
        canvas = page.locator("#stage canvas")
        canvas.scroll_into_view_if_needed()
        for _ in range(12):
            box = canvas.bounding_box()
            x, y = box["x"] + 40, box["y"] + box["height"] / 2
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + box["height"] / 7, y, steps=3)
            page.mouse.up()
            page.wait_for_timeout(60)
            found = page.evaluate(BOXES)
            assert (found["overlaps"], found["onMachine"], found["outside"]) == (0, 0, 0)
        browser.close()


def test_focus_is_not_left_on_a_hidden_control(sync_api: Any, url: str) -> None:
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(**LAUNCH)
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        page.goto(url)
        page.wait_for_selector("#stage[data-ready]", timeout=20000)
        page.focus("#parts [data-key=brake-disc]")
        for width in (360, 1366):
            page.set_viewport_size({"width": width, "height": 800})
            page.wait_for_timeout(300)
            assert page.evaluate(
                "document.activeElement !== document.body && document.activeElement.checkVisibility()"
            )
        browser.close()


@pytest.mark.parametrize("width,height", [(1366, 768), (360, 800)])
def test_markers_and_line_ends_select_their_own_part(sync_api: Any, url: str, width: int, height: int) -> None:
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(**LAUNCH)
        page = browser.new_page(viewport={"width": width, "height": height}, has_touch=True)
        page.goto(url)
        page.wait_for_selector("#stage[data-ready]", timeout=20000)
        keys = page.eval_on_selector_all("#stage button", "n => n.map(e => e.dataset.key)")
        assert len(keys) == 10
        pressed = "#parts [aria-pressed=true]"

        def whole() -> None:
            # Selection updates aria-pressed before the first frame of the close-up.
            page.wait_for_selector("#stage[data-view=part]", timeout=20000)
            page.click(".whole")
            page.wait_for_selector("#stage[data-view=whole]", timeout=20000)

        for key in keys:
            page.tap(f"#stage button[data-key={key}]")
            assert page.get_attribute(pressed, "data-key") == key
            whole()
        for key in reversed(keys):
            page.locator("#stage").scroll_into_view_if_needed()
            dot = page.locator(f"#stage g[data-key={key}] circle")
            box = page.locator("#stage").bounding_box()
            page.mouse.click(box["x"] + float(dot.get_attribute("cx")),
                             box["y"] + float(dot.get_attribute("cy")))
            assert page.get_attribute(pressed, "data-key") == key
            whole()
        browser.close()


def test_click_approaches_part_then_returns_to_the_whole_machine(sync_api: Any, url: str) -> None:
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(**LAUNCH)
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.goto(url)
        page.wait_for_selector("#stage[data-ready]", timeout=30000)
        assert page.get_attribute("#stage", "data-view") == "whole"
        assert page.locator(".whole").is_hidden()
        page.click("#picker > summary")
        page.click('#parts [data-key="cylinder-gland"]')
        page.wait_for_selector("#stage[data-view=part]", timeout=20000)
        assert page.locator(".whole").is_visible()
        page.click(".whole")
        page.wait_for_selector("#stage[data-view=whole]")
        assert page.locator(".whole").is_hidden()
        browser.close()


def test_ten_parts_answer_on_all_four_serials(sync_api: Any, url: str) -> None:
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(**LAUNCH)
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        page.goto(url)
        page.wait_for_selector("#stage[data-model='px210-real.glb']", timeout=30000)
        page.wait_for_selector("#panel[data-state=value]")
        assert "4200" in page.inner_text("#panel-title")
        assert "WARNING" in page.inner_text("#panel")
        keys = page.eval_on_selector_all("#parts [data-key]", "n => n.map(e => e.dataset.key)")
        assert len(keys) == 10
        for serial in (4200, 4999, 5000, 5200):
            page.click(f'[data-serial="{serial}"]')
            for key in keys:
                page.click(f'#parts [data-key="{key}"]')
                page.wait_for_selector("#panel[data-state=value]")
                assert page.locator(".value .converted").count() == 1
                assert page.inner_text("#panel-title").endswith(str(serial))
        browser.close()


def test_without_webgl_the_list_is_open_and_does_everything(sync_api: Any, url: str) -> None:
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(**LAUNCH)
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.add_init_script("HTMLCanvasElement.prototype.getContext = () => null")
        page.goto(url)
        page.focus("#parts [data-key=injector]")
        page.keyboard.press("Enter")
        page.click('[data-serial="5000"]')
        page.wait_for_selector("#panel[data-state=value]")
        assert page.evaluate("picker.open && document.getElementById('stage').hidden")
        browser.close()


def recording() -> dict[str, Any]:
    """A recording built from the marked test answers, so it still says TEST DATA."""
    answers = json.loads(SERVE.with_name("answers.json").read_text("utf-8"))
    return {"commit": "test000fixture", "answers": answers}


def static_host(saved: dict[str, Any] | None, status: int = 405) -> Any:
    def serve(route: Any) -> None:
        path = route.request.url.removeprefix(ORIGIN).split("?")[0]
        if path.startswith("/v1/"):
            route.fulfill(status=status, body="")
        elif path == "/data/recorded3d.json" and saved:
            route.fulfill(json=saved)
        else:
            file = WEB / path.lstrip("/")
            file = file / "index.html" if file.is_dir() else file
            if path == "/data/recorded3d.json" or not file.is_file():
                route.fulfill(status=404, body="")
            else:
                kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
                route.fulfill(body=file.read_bytes(), content_type=kind)

    return serve


@pytest.mark.parametrize("saved", [recording(), None], ids=["recorded", "nothing"])
def test_without_a_server_only_a_recording_is_shown(sync_api: Any, saved: dict[str, Any] | None) -> None:
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(**LAUNCH)
        page = browser.new_page()
        page.route(f"{ORIGIN}/**", static_host(saved))
        page.goto(f"{ORIGIN}/machine3d/?lang=pt")
        page.wait_for_selector(f'#panel[data-state="{"value" if saved else "offline"}"]')
        text = page.inner_text("#panel")
        if saved:
            assert "API fora do ar. Exemplo gravado" in text and "commit test000" in text
            assert "Safety: hydraulic lockout." in text
            assert "Tradução: Segurança: bloqueio hidráulico." in text
            assert "retentor do motor de giro" in page.inner_text("#panel-title").lower()
            assert "4200" in page.inner_text("#panel-title")
            page.click('[data-serial="5200"]')
            page.wait_for_selector('#panel[data-state="value"]')
            assert "5200" in page.inner_text("#panel-title")
        else:
            assert text == "API fora do ar."
        browser.close()


@pytest.mark.parametrize("status", [405, 429])
@pytest.mark.parametrize("lang", ["en", "pt"])
def test_recorded_value_stays_on_the_first_phone_screen(sync_api: Any, lang: str, status: int) -> None:
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(**LAUNCH)
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.route(f"{ORIGIN}/**", static_host(recording(), status))
        page.goto(f"{ORIGIN}/machine3d/?lang={lang}")
        page.wait_for_selector("#stage[data-ready]")
        page.click("#picker > summary")
        page.click('#parts [data-key="swing-motor-seal"]')
        page.click('[data-serial="4200"]')
        page.wait_for_selector('#panel[data-state="value"]')
        page.evaluate("scrollTo(0, 0)")
        safety = page.locator(".safety").bounding_box()
        value = page.locator(".value").bounding_box()
        assert safety and value
        assert safety["y"] + safety["height"] <= value["y"]
        assert value["y"] + value["height"] <= 800
        browser.close()
