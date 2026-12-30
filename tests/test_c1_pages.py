"""C1: Evaluation leads with Recall@5, and How it works matches the demo."""

import json
import re
import threading
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
FAIR_EN = "Text mode never states a value by design, so its score is not a fair comparison."
FAIR_PT = "O modo texto nunca informa um valor, por construção, então a nota dele não é uma comparação justa."
NEWER_EN = "This demo runs a newer version than the code published on GitHub."
NEWER_PT = "Esta demonstração roda uma versão mais nova que o código publicado no GitHub."
SCORE = re.compile(r"\b\d+/\d+\b|\b[01]\.\d{3}\b|\b[0-9a-f]{40}\b")


def _page(name: str) -> str:
    return (WEB / name).read_text("utf-8")


def test_scores_are_read_from_the_file_not_typed_in() -> None:
    data = json.loads((WEB / "data" / "evaluation.json").read_text("utf-8"))
    assert data["splits"]["test"]["text"]["recall"] == "0.733"
    assert data["splits"]["test"]["hybrid"]["recall"] == "0.933"
    for name in ("evaluation.html", "evaluation.js"):
        assert not SCORE.search(_page(name))


def test_how_it_works_drops_main_file_links_and_states_the_limits() -> None:
    page = _page("how.html")
    assert "blob/main/" not in page
    assert NEWER_EN in page and NEWER_PT in page
    assert "The manuals in this demo are synthetic" in page
    assert "caso real de fonte pública" in page
    assert "loads only public and dealer" in page
    assert "notas internas ficam fora da memória" in page
    assert "Internal notes are loaded" not in page
    assert "notas internas são carregadas" not in page
    assert "fictional" in page and re.search("fictíci[oa]s", page)
    script = (WEB / "evaluation.js").read_text("utf-8")
    assert "/commit/${commit}" in script


def test_the_warning_sits_with_the_held_out_score() -> None:
    script = _page("evaluation.js")
    held = script.split("held-screen", 1)[1].split("Measured at commit", 1)[0]
    assert "recallFirst()" in script.split("held-screen", 1)[0]
    assert "fairNote()" in held
    assert "textMode" not in script
    assert FAIR_EN in script and FAIR_PT in script


@pytest.fixture(scope="module")
def site_url() -> Iterator[str]:
    handler = partial(SimpleHTTPRequestHandler, directory=str(WEB))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/"
    finally:
        server.shutdown()


def _chrome() -> str | None:
    import os
    import shutil

    for candidate in (
        os.environ.get("C1_CHROME"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ):
        if candidate and Path(candidate).is_file():
            return candidate
    return None


@pytest.mark.parametrize("width", [360, 1440])
@pytest.mark.parametrize("lang", ["", "?lang=pt"])
@pytest.mark.parametrize("path", ["evaluation.html", "how.html"])
def test_pages_do_not_spill_sideways(site_url: str, width: int, lang: str, path: str) -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = _chrome()
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=chrome, args=["--no-sandbox"]
        ) if chrome else playwright.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 900})
        page.goto(site_url + path + lang)
        page.wait_for_timeout(300)
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        if path == "evaluation.html":
            data = json.loads((WEB / "data" / "evaluation.json").read_text("utf-8"))
            text = data["splits"]["test"]["text"]["recall"]
            hybrid = data["splits"]["test"]["hybrid"]["recall"]
            if lang:
                text, hybrid = text.replace(".", ","), hybrid.replace(".", ",")
            recall = page.locator(".recall-first")
            assert recall.count() == 1
            shown = recall.inner_text()
            assert text in shown and hybrid in shown
            assert (page.locator("#scores").text_content() or "").lstrip().startswith("Recall@5")
            note = FAIR_PT if lang else FAIR_EN
            fair = page.locator("#fair-note")
            assert fair.inner_text() == note
            correct = page.locator("tr.correct").first
            box = fair.bounding_box()
            row = correct.bounding_box()
            assert box and row
            same_band = abs((box["y"] + box["height"] / 2) - (row["y"] + row["height"] / 2)) < 180
            beside = box["x"] >= row["x"] + row["width"] - 8
            stacked = box["y"] >= row["y"] and box["y"] < row["y"] + 420
            assert beside or same_band or stacked
            assert (page.locator("#scores h2").first.text_content() or "").startswith("Recall@5")
            assert "Where hybrid mode failed" not in (page.locator(".recall-first").text_content() or "")
        browser.close()
