"""Legacy links and saved language preferences must still yield English pages."""
import os
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1] / "web"
PAGES = ("index.html", "how.html", "evaluation.html", "real-sources.html", "machine3d/")
CHROME = os.environ.get("CHROME_PATH")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        return


def serve() -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def launch(playwright: Any) -> Any:
    args = ["--no-sandbox", "--disable-dev-shm-usage"]
    if CHROME:
        return playwright.chromium.launch(executable_path=CHROME, args=args)
    return playwright.chromium.launch(args=args)


def test_page_language() -> None:
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    server = serve()
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    try:
        with sync_playwright() as playwright:
            browser = launch(playwright)
            context = browser.new_context(locale="pt-BR", reduced_motion="reduce")
            context.add_init_script("localStorage.setItem('lang', 'pt')")
            page = context.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            for path in PAGES:
                for query in ("", "?lang=pt"):
                    response = page.goto(base + path + query)
                    assert response and response.ok
                    assert page.get_attribute("html", "lang") == "en"
                    assert page.locator(".descriptor").text_content() == "Heavy equipment"
                    assert page.locator("[data-lang], .lang").count() == 0
                    assert page.locator('meta[name="google"][content="notranslate"]').count() == 1
                    assert page.locator('meta[name="description"]').get_attribute("content")
                    assert page.locator("a.talk").inner_text() == "Talk to Ambern"
                    href = page.locator("a.talk").get_attribute("href")
                    assert href and href.split("?")[0] == "mailto:vinicius@ambern.dev"
                    assert not page.locator('a[href*="lang="]').count()
                    assert page.evaluate("localStorage.getItem('lang')") == "pt"
                    assert page.locator("ambern-nav .ambnav-logo img").is_visible()
                    assert page.locator("ambern-next .ambnext-go").is_visible()
                    assert not errors, (path, errors)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
