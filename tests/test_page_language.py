"""Language on every page: ?lang, then the explicit choice, then the browser."""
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


def wait_copy(page: Any, portuguese: bool) -> None:
    page.wait_for_function(
        """(wantPt) => {
          const lang = document.documentElement.lang
          const text = document.querySelector('h1')?.textContent
          return wantPt ? lang === 'pt-BR' && text === 'Como funciona'
                        : lang === 'en' && text === 'How it works'
        }""",
        arg=portuguese,
    )


def test_page_language() -> None:
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

    server = serve()
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    try:
        with sync_playwright() as playwright:
            browser = launch(playwright)
            for locale, query, portuguese in (
                ("pt-BR", "", True),
                ("pt-PT", "", True),
                ("en-US", "", False),
                ("de-DE", "", False),
                ("pt-BR", "?lang=en", False),
                ("en-US", "?lang=pt", True),
                ("en-US", "?lang=pt-PT", True),
                ("pt-BR", "?lang=fr", False),
            ):
                context = browser.new_context(locale=locale)
                page = context.new_page()
                page.goto(base + "how.html" + query)
                wait_copy(page, portuguese)
                stored = page.evaluate("() => Object.keys(localStorage)")
                assert stored == [], (locale, query, stored)
                context.close()

            context = browser.new_context(locale="en-US")
            context.add_init_script("localStorage.setItem('lang', 'pt')")
            page = context.new_page()
            page.goto(base + "how.html")
            wait_copy(page, True)
            page.goto(base + "how.html?lang=en")
            wait_copy(page, False)
            assert page.evaluate("() => localStorage.getItem('lang')") == "pt"
            context.close()

            context = browser.new_context(locale="fr-FR")
            page = context.new_page()
            page.goto(base + "how.html")
            wait_copy(page, False)
            page.click('[data-lang="pt"]')
            wait_copy(page, True)
            assert "lang=pt" in page.url
            assert page.evaluate("() => Object.entries(localStorage)") == [["lang", "pt"]]
            page.goto(base + "evaluation.html")
            page.wait_for_function("() => document.documentElement.lang === 'pt-BR'")
            context.close()

            context = browser.new_context(locale="en-US")
            page = context.new_page()
            page.goto(base + "real-sources.html")
            page.wait_for_selector("#source-question")
            page.fill("#source-question", "RS-SECRET-question")
            page.click('[data-lang="pt"]')
            page.wait_for_function("() => document.documentElement.lang === 'pt-BR'")
            kept = page.evaluate(
                """() => ({
                  local: Object.entries(localStorage),
                  session: Object.entries(sessionStorage),
                  cookie: document.cookie,
                  url: location.href
                })"""
            )
            assert kept["local"] == [["lang", "pt"]]
            assert kept["session"] == []
            assert kept["cookie"] == ""
            assert "RS-SECRET-question" not in kept["url"]
            assert page.input_value("#source-question") == "RS-SECRET-question"
            context.close()

            context = browser.new_context(locale="pt-BR")
            page = context.new_page()
            for path in PAGES:
                page.goto(base + path)
                page.wait_for_function("() => document.documentElement.lang === 'pt-BR'")
                meta = page.locator('meta[name="google"][content="notranslate"]')
                assert meta.count() == 1, path
            page.goto(base + "index.html")
            page.wait_for_function(
                "() => document.querySelector('.descriptor')?.textContent === 'Máquinas pesadas'"
            )
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    test_page_language()
    print("PASS")
