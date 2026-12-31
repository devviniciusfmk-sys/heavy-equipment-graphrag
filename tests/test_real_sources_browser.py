"""Browser tests for the workshop API, including the frozen v2.1 examples.

The page is ``web/real-sources.html``. It uses the language rule in ``base.js``
(query, explicit choice, browser) and the existing ``[data-lang]`` buttons.
This version asks only ``/v1/real``. It has no pages route and no fictional route.

- ``#source-form``, ``#source-question``, ``#source-submit``. No model or serial.
- ``#try-real button.chip`` lists the six answered real questions. A chip fills
  the box and does not post.
- ``#source-result`` carries ``data-state`` (idle, loading, answered, empty, refused,
  limit, error, offline) and ``data-reason`` for a reason code.
- ``[data-step="question|machine|sections|graph|safety|source"]`` only for a step the
  screen was given. A raw ``path`` never reaches the DOM.
- ``[data-seal="real"]`` marks the real source. The product does not read
  ``X-Demo-Example``. A preview mark is injected by the test, with the words
  "Example data" or "Dados de exemplo". The shipped tree has no
  ``data-sample="true"``, ``.sample``, the EN/PT example strip, or
  ``example-sources.js``.
- POST ``/v1/real`` sends ``question`` and ``language`` only.
- ``all_cards`` is refused (``no_safe_reference``, no list). More than three items
  on an answered list, including ``all_cases``, stay behind a native
  ``button[data-show-all]`` ("Show all" / "Ver tudo", with the count). One to
  three items have no button.
- ``[data-step="graph"]`` labels one branch per edge, grouped by card. Empty or
  missing edges draw no graph and do not name one.
"""

import hashlib
import json
import re
import socket
import threading
import time
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest
import uvicorn
from webdemo.server import create_demo_app

ROOT = Path(__file__).resolve().parents[1]
GLB = ROOT / "web/machine3d/px210-real.glb"
GLB_SHA256 = "63cb3bd504b45ac7994ab9afb3f233a51de72ea373d3d8dff9627280bda08d8e"
EXAMPLE_MARKERS = (
    "G1 local adapter",
    "Controlled failure or quota state",
    "Not an observed service response",
    "ASGI in process. Local reviewed sources and synthetic corpus.",
)
EXAMPLES = ROOT / "tests/fixtures/real-sources-v21.json"
EXAMPLES_SHA256 = "1a9e54cebd2f71fbdd5625b06b4e85e17567f7873131a7c84882f61bc7203e15"
EXAMPLE_QUESTIONS = (
    "M9 track adjuster cylinder condition",
    "O que exige 30 CFR 56.14105?",
    "MSHA loader roll",
    "All seven MSHA cases",
    "why does my track keep coming off?",
    "a esteira não segura a tensão",
)
SAMPLE_MARKERS = (
    'data-sample="true"',
    "data-sample='true'",
    "data-sample=true",
    "data-sample-mark",
    "Example data · not live",
    "Dados de exemplo · não é ao vivo",
    "DADO DE EXEMPLO · NÃO É AO VIVO",
)
SAMPLE_CLASS = re.compile(r"class\s*=\s*[\"'][^\"']*\bsample\b|(?<![\w-])\.sample(?![\w-])")
STEP_VALUES = {"question", "machine", "sections", "graph", "safety", "source"}
UNINFORMED_STEPS = ("machine", "sections", "graph", "source")
RAW_PATH = "PATH-RAW-9e1b"
CARD_TITLE = "Track adjuster cylinder condition"
HTTPS_LINK = "https://www.ecfr.gov/current/title-30/section-56.14105"
HTTP_LINK = "http://example.test/not-secure"
FICTION_SENTINELS = (
    "918273 N·m",
    "TOOL-SENTINEL-9c",
    "PART-SENTINEL-7731",
    "STEP-FROM-FICTION",
)
FORBIDDEN = (
    "google cloud",
    "exército",
    "u.s. army",
    "us army",
    "production use",
    "uso em produção",
)


def playwright_api() -> Any:
    return pytest.importorskip("playwright.sync_api")


def expect(locator: Any) -> Any:
    return playwright_api().expect(locator)


@pytest.fixture(scope="module")
def url() -> Iterator[str]:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_demo_app(), port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/"
    server.should_exit = True
    thread.join()


@pytest.fixture(scope="module")
def browser() -> Iterator[Any]:
    with playwright_api().sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def with_notice(payload: dict[str, Any]) -> dict[str, Any]:
    """Upgrade card fixtures without changing the original v2.1 contract file."""
    if any(item.get("kind") == "card" for item in payload.get("items", [])):
        notice = "30 CFR 56.14105 test advisory. " + HTTPS_LINK
        payload.setdefault("path", {}).setdefault("safety", []).append(
            {"rule": "repair_lockout", "reason": notice}
        )
    return payload


def real_body(
    status: str,
    reason: str | None,
    text: str,
    items: list[dict[str, Any]],
    language: str = "en",
) -> dict[str, Any]:
    return with_notice({
        "origin": "real",
        "language": language,
        "status": status,
        "reason": reason,
        "text": text,
        "items": items,
    })


def card_item(**extra: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "kind": "card",
        "section_id": "G1-T01",
        "title": CARD_TITLE,
        "text": "Track adjuster cylinder condition. Printed page 2-19, PDF page 80.",
        "page": "2-19",
        "pdf_page": 80,
        "link": HTTPS_LINK,
    }
    item.update(extra)
    return item


def fulfill(
    route: Any, status: int, payload: dict[str, Any] | None, headers: dict[str, str] | None = None
) -> None:
    hdrs = {"content-type": "application/json"}
    if headers:
        hdrs.update(headers)
    body = json.dumps(payload) if payload is not None else "not-json"
    if payload is None:
        hdrs["content-type"] = "text/plain"
    route.fulfill(status=status, headers=hdrs, body=body)


def posted(request: Any) -> dict[str, Any]:
    body = request.post_data_json
    assert isinstance(body, dict)
    return body


def same_origin(requests: list[Any], page_url: str) -> None:
    host = urlparse(page_url).netloc
    for request in requests:
        assert urlparse(request.url).netloc == host, request.url


def question_of(count: int, spaced: bool = False, emoji: bool = False) -> str:
    if emoji:
        return ("M" * (count - 1)) + "😀"
    if spaced:
        unit = "x "
        repeats, rest = divmod(count, len(unit))
        return unit * repeats + ("x" * rest)
    return "M" * count


def open_home(browser: Any, url: str) -> Any:
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_default_timeout(5000)
    page.goto(url)
    page.wait_for_selector("#result article")
    return page


def open_source(
    browser: Any,
    url: str,
    lang: str = "en",
    width: int = 1440,
    traffic: list[Any] | None = None,
) -> Any:
    height = 800 if width <= 360 else 900
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_default_timeout(5000)
    try:
        if traffic is not None:
            page.on("request", lambda request: traffic.append(request))
        query = "?lang=pt" if lang == "pt" else ""
        page.goto(url + "real-sources.html" + query)
        page.wait_for_selector("#source-form")
        page.wait_for_selector("#source-result")
        page.wait_for_selector("#try-real button.chip")
        assert page.locator("#try-real button.chip").count() == 6
        assert page.locator("#source-model").count() == 0
        assert page.locator("#source-serial").count() == 0
        assert page.locator("#machine-fields").count() == 0
        assert page.locator('button[data-route="pages"]').count() == 0
        assert page.locator('button[data-route="fictional"]').count() == 0
        hrefs = page.locator("a").evaluate_all("els => els.map(a => a.getAttribute('href'))")
        for href in hrefs:
            if not isinstance(href, str):
                continue
            assert "/v1/pages" not in href
            assert "/v1/fictional" not in href
            assert "#pages" not in href
            assert "#fictional" not in href
    except Exception:
        page.close()
        raise
    return page


def choose(page: Any, route: str) -> None:
    assert route == "real"
    assert page.locator('button[data-route="pages"], button[data-route="fictional"]').count() == 0


def ask(
    page: Any,
    route: str,
    question: str,
    payload: dict[str, Any] | None,
    status: int = 200,
    headers: dict[str, str] | None = None,
    body: str | None = None,
    before_submit: Any = None,
) -> dict[str, Any]:
    seen: dict[str, Any] = {}

    def handle(intercepted: Any) -> None:
        if intercepted.request.post_data_json is not None:
            seen["body"] = posted(intercepted.request)
        seen["url"] = intercepted.request.url
        if payload is None and body is not None:
            intercepted.fulfill(status=status, headers={"content-type": "text/plain"}, body=body)
            return
        fulfill(intercepted, status, payload, headers)

    page.route(f"**/v1/{route}", handle)
    choose(page, route)
    page.locator("#source-question").fill(question)
    if before_submit is not None:
        before_submit()
    page.locator("#source-submit").click()
    expect(page.locator("#source-result")).not_to_have_attribute(
        "data-state", "loading", timeout=5000
    )
    assert "url" in seen, f"the question was not posted to /v1/{route}"
    return seen


def result_text(page: Any) -> str:
    text = page.inner_text("#source-result")
    assert isinstance(text, str)
    return text


def step_names(page: Any) -> list[str]:
    names = page.locator("[data-step]").evaluate_all(
        "els => els.map(el => el.getAttribute('data-step'))"
    )
    assert isinstance(names, list)
    return names


def assert_no_sample_seal(page: Any) -> None:
    assert page.locator('[data-sample="true"], [data-sample-mark], .sample').count() == 0
    shown = page.inner_text("body")
    for marker in SAMPLE_MARKERS:
        if marker.startswith("data-sample"):
            continue
        assert marker not in shown


def visible_example(page: Any) -> str:
    marks = page.locator("[data-example]")
    shown: list[str] = []
    for index in range(marks.count()):
        mark = marks.nth(index)
        if mark.is_visible():
            shown.append(mark.inner_text())
    return "\n".join(shown)


def preset_still_answers(browser: Any, url: str) -> None:
    page = open_home(browser, url)
    page.select_option("#machine", "pl150-2600")
    # Changing the machine replaces the preset buttons when the answer arrives.
    page.wait_for_selector('#result[aria-busy="false"]')
    if not page.is_visible("#choices"):
        page.click("#presets summary")
    page.locator('#choices button[data-question="return-filter"]').click()
    page.wait_for_selector("#result p.answer")
    shown = page.inner_text("#result p.answer")
    assert shown.strip()
    assert "unavailable" not in shown.casefold()
    page.close()


def test_home_keeps_the_existing_demo_without_deferred_routes(browser: Any, url: str) -> None:
    page = open_home(browser, url)
    hrefs = page.locator("a").evaluate_all("els => els.map(a => a.getAttribute('href'))")
    assert page.locator("#presets").count() == 1
    assert page.locator("#source-form").count() == 0
    for href in hrefs:
        if not isinstance(href, str):
            continue
        assert "#fictional" not in href
        assert "#pages" not in href
        assert "/v1/pages" not in href
        assert "/v1/fictional" not in href
    page.close()


def test_shipped_model_is_the_approved_glb() -> None:
    assert hashlib.sha256(GLB.read_bytes()).hexdigest() == GLB_SHA256


def test_contract_examples_are_the_frozen_v21() -> None:
    digest = hashlib.sha256(EXAMPLES.read_bytes()).hexdigest()
    assert digest == EXAMPLES_SHA256
    cases = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    assert isinstance(cases, list)
    assert len(cases) == 71
    real = [row for row in cases if row["path"] == "/v1/real"]
    assert len(real) == 16
    torque = next(row for row in cases if row["case"] == "torque_with_page")
    item = torque["response"]["items"][0]
    assert set(item) >= {"kind", "page", "pdf_page", "link"}
    assert "text" not in item
    real_reasons = {
        row["response"]["reason"]
        for row in real
        if row["response"].get("status") == "refused"
    }
    assert "no_evidence" not in real_reasons
    cards = next(row for row in real if row["case"] == "all_cards")
    assert cards["response"]["status"] == "refused"
    assert cards["response"]["reason"] == "no_safe_reference"
    assert cards["response"]["items"] == []
    answered = [
        row["request"]["question"]
        for row in real
        if row["response"].get("status") == "answered"
    ]
    assert answered == list(EXAMPLE_QUESTIONS)


def test_source_page_starts_idle(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    result = page.locator("#source-result")
    assert result.get_attribute("data-state") == "idle"
    assert CARD_TITLE not in result.inner_text()
    assert visible_example(page) == ""
    assert_no_sample_seal(page)
    assert step_names(page) == []
    page.close()


def test_real_sources_shows_loading(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    pending: list[Any] = []
    page.route("**/v1/real", lambda route: pending.append(route))
    choose(page, "real")
    page.locator("#source-question").fill("M9 track adjuster cylinder condition")
    page.locator("#source-submit").click()
    expect(page.locator("#source-result")).to_have_attribute("data-state", "loading")
    assert pending, "the real question was not posted to /v1/real"
    fulfill(pending[0], 200, real_body("answered", None, "Approved M9 cards.", [card_item()]))
    expect(page.locator("#source-result")).to_have_attribute("data-state", "answered", timeout=5000)
    assert CARD_TITLE in result_text(page)
    assert page.locator('[data-seal="real"]').count() >= 1
    page.close()


def torque_card() -> dict[str, Any]:
    """The client keeps only kind, page, pdf_page and link on a torque refusal."""
    cases = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    case = next(row for row in cases if row["case"] == "torque_with_page")
    item = case["response"]["items"][0]
    assert isinstance(item, dict)
    return {key: item[key] for key in ("kind", "page", "pdf_page", "link")}


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_torque_refusal_shows_the_page_and_hides_the_text(
    browser: Any, url: str, lang: str
) -> None:
    page = open_source(browser, url, lang)
    card = torque_card()
    text = "HIDDEN-TORQUE-TEXT do not state a torque value 918273 N·m"
    payload = real_body("refused", "torque_without_value", text, [card], language=lang)
    seen = ask(page, "real", "M9 track adjuster cylinder torque", payload)
    assert set(seen["body"]) == {"question", "language"}
    assert seen["body"]["language"] == lang
    assert urlparse(seen["url"]).query == ""
    result = page.locator("#source-result")
    assert result.get_attribute("data-state") == "refused"
    assert result.get_attribute("data-reason") == "torque_without_value"
    shown = result.inner_text()
    assert "torque_without_value" not in shown
    assert page.locator("#source-result h2").inner_text().strip()
    assert card["page"] in shown
    assert "HIDDEN-TORQUE-TEXT" not in shown
    assert "N·m" not in shown
    assert CARD_TITLE not in shown
    page.close()


def test_real_sources_empty_shows_the_reason(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    reason = "no_safe_reference"
    payload: dict[str, Any] = real_body("refused", reason, "EMPTY-TEXT-SHOULD-STAY", [])
    ask(page, "real", "M9 cards with no safe reference", payload)
    result = page.locator("#source-result")
    assert result.get_attribute("data-state") == "empty"
    assert result.get_attribute("data-reason") == reason
    shown = result.inner_text()
    assert reason not in shown
    assert page.locator("#source-result h2").inner_text().strip()
    assert "EMPTY-TEXT-SHOULD-STAY" not in shown
    page.close()


@pytest.mark.parametrize(
    ("kind", "status", "reason"),
    [("limit", 429, "daily_visitor_limit"), ("error", 500, "internal_error")],
)
def test_limit_and_error_keep_the_preset_questions(
    browser: Any, url: str, kind: str, status: int, reason: str
) -> None:
    page = open_source(browser, url)
    question = f"RS-{kind}-4f8c2a M9 cards"
    payload = {"status": "rejected", "reason": reason}
    ask(page, "real", question, payload, status=status)
    result = page.locator("#source-result")
    assert result.get_attribute("data-state") == kind
    assert result.get_attribute("data-reason") == reason
    shown = result.inner_text()
    assert reason not in shown
    assert page.locator("#source-result h2").inner_text().strip()
    assert question not in shown
    assert "Traceback" not in shown
    page.close()
    preset_still_answers(browser, url)


def test_offline_keeps_the_preset_questions(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    question = "RS-offline-4f8c2a M9 cards"
    page.route("**/v1/real", lambda route: route.abort("internetdisconnected"))
    choose(page, "real")
    page.locator("#source-question").fill(question)
    page.locator("#source-submit").click()
    expect(page.locator("#source-result")).to_have_attribute("data-state", "offline", timeout=5000)
    assert page.locator("#source-result").get_attribute("data-reason") == "network_error"
    shown = result_text(page)
    assert "network_error" not in shown
    assert page.locator("#source-result h2").inner_text().strip()
    assert question not in shown
    page.close()
    preset_still_answers(browser, url)


def test_deadline_and_invalid_response_are_errors(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    question = "RS-deadline-4f8c2a M9 cards"
    payload = {"status": "rejected", "reason": "deadline_exceeded"}
    ask(page, "real", question, payload, status=503)
    assert page.locator("#source-result").get_attribute("data-state") == "error"
    assert page.locator("#source-result").get_attribute("data-reason") == "deadline_exceeded"
    assert "deadline_exceeded" not in result_text(page)
    assert page.locator("#source-result h2").inner_text().strip()
    assert question not in result_text(page)
    page.close()

    page = open_source(browser, url)
    question = "RS-invalid-4f8c2a M9 cards"
    ask(page, "real", question, None, status=200, body="not-json")
    assert page.locator("#source-result").get_attribute("data-state") == "error"
    assert page.locator("#source-result").get_attribute("data-reason") == "invalid_response"
    assert "invalid_response" not in result_text(page)
    assert page.locator("#source-result h2").inner_text().strip()
    assert question not in result_text(page)
    page.close()


def contract_case(name: str) -> dict[str, Any]:
    rows = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    assert isinstance(rows, list)
    found = next(row for row in rows if isinstance(row, dict) and row.get("case") == name)
    assert isinstance(found, dict)
    return found


def response_copy(case: dict[str, Any]) -> dict[str, Any]:
    payload = json.loads(json.dumps(case["response"]))
    assert isinstance(payload, dict)
    return payload


def test_path_that_was_not_informed_is_not_drawn(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    payload = real_body("answered", None, "Approved M9 cards.", [card_item()])
    payload["path"].update({"raw": RAW_PATH, "steps": [{"name": "graph"}]})
    payload["steps"] = [{"label": RAW_PATH}]
    ask(page, "real", "M9 track adjuster cylinder condition", payload)
    shown = page.inner_text("body")
    assert CARD_TITLE in result_text(page)
    assert RAW_PATH not in shown
    names = step_names(page)
    assert set(names) <= STEP_VALUES
    for name in UNINFORMED_STEPS:
        assert name not in names, name
    page.close()


def test_informed_path_groups_are_drawn(browser: Any, url: str) -> None:
    case = contract_case("card")
    question = case["request"]["question"]
    assert isinstance(question, str)
    payload = response_copy(case)
    path = payload["path"]
    assert isinstance(path, dict)
    path["raw"] = RAW_PATH
    page = open_source(browser, url, "en")
    seen = ask(page, "real", question, payload)
    assert seen["body"]["language"] == "en"
    assert set(step_names(page)) == {"machine", "sections", "graph", "source", "safety"}
    assert "M9 ACE" in page.locator('[data-step="machine"]').inner_text()
    assert "G1-T01" not in result_text(page)
    source = page.locator('[data-step="source"]').inner_text()
    assert "2-19" in source
    assert question in page.inner_text("body")
    hrefs = page.locator("#source-result a").evaluate_all(
        "els => els.map(a => a.getAttribute('href'))"
    )
    assert path["sources"][0]["link"] in hrefs
    assert RAW_PATH not in page.inner_text("body")
    page.close()


def test_uninformed_real_steps_stay_out(browser: Any, url: str) -> None:
    case = contract_case("standard")
    question = case["request"]["question"]
    assert isinstance(question, str)
    payload = response_copy(case)
    page = open_source(browser, url, "pt")
    seen = ask(page, "real", question, payload)
    assert set(seen["body"]) == {"question", "language"}
    assert seen["url"].rstrip("/").endswith("/v1/real")
    assert "/v1/fictional" not in seen["url"]
    assert "/v1/pages" not in seen["url"]
    assert set(step_names(page)) == {"source"}
    shown = page.inner_text("body")
    for absent in ("INDICATES", "n1", "n2", "n3", "PL-150", "safe_omission", "v4_refusal"):
        assert absent not in shown
    page.close()


def test_standard_pt_answer_keeps_https_and_omits_http(browser: Any, url: str) -> None:
    case = contract_case("standard")
    question = case["request"]["question"]
    assert isinstance(question, str)
    payload = response_copy(case)
    page = open_source(browser, url, "pt")
    seen = ask(page, "real", question, payload)
    assert seen["body"]["language"] == "pt"
    shown = result_text(page)
    answer = payload["text"]
    assert isinstance(answer, str) and answer
    assert answer in shown
    assert "30 CFR 56.14105" in shown
    assert set(step_names(page)) == {"source"}
    assert "2-19" not in shown
    hrefs = page.locator("#source-result a").evaluate_all(
        "els => els.map(a => a.getAttribute('href'))"
    )
    item = payload["items"][0]
    assert isinstance(item, dict)
    assert item["link"] in hrefs
    assert item["scope_link"] in hrefs
    path = payload["path"]
    assert isinstance(path, dict)
    sources = path["sources"]
    assert isinstance(sources, list) and sources
    assert sources[0]["page"] is None
    assert all(row["link"] in hrefs for row in sources)
    assert all(isinstance(href, str) and href.startswith("https:") for href in hrefs)
    assert HTTP_LINK not in hrefs
    page.close()


def test_all_cards_is_refused(browser: Any, url: str) -> None:
    case = contract_case("all_cards")
    question = case["request"]["question"]
    assert isinstance(question, str)
    payload = response_copy(case)
    page = open_source(browser, url, "pt")
    seen = ask(page, "real", question, payload)
    assert seen["body"]["language"] == "pt"
    assert seen["url"].rstrip("/").endswith("/v1/real")
    result = page.locator("#source-result")
    assert result.get_attribute("data-state") == "empty"
    assert result.get_attribute("data-reason") == "no_safe_reference"
    shown = result.inner_text()
    assert "no_safe_reference" not in shown
    assert page.locator("#source-result h2").inner_text().strip()
    assert "Traceback" not in shown
    assert payload["text"] not in shown
    assert page.locator("#source-result [data-show-all]").count() == 0
    assert page.locator("#source-result article.item").count() == 0
    assert page.locator("#source-result [data-step='graph']").count() == 0
    page.close()


def test_all_cases_stay_behind_show_all(browser: Any, url: str) -> None:
    case = contract_case("all_cases")
    question = case["request"]["question"]
    assert isinstance(question, str)
    payload = response_copy(case)
    page = open_source(browser, url, "en")
    seen = ask(page, "real", question, payload)
    assert seen["body"]["language"] == "en"
    result = page.locator("#source-result")
    assert result.get_attribute("data-state") == "answered"
    shown = result.inner_text()
    assert payload["text"] in shown
    assert "Traceback" not in shown
    assert set(step_names(page)) == {"graph", "source"}
    items = payload["items"]
    assert isinstance(items, list)
    assert len(items) == 7
    labels = [item_label(item) for item in items]
    reveal_full_list(page, "Show all", 7)
    shown = result.inner_text()
    for label in labels:
        assert label in shown
    assert page.locator("#source-result .trail article.item").count() == 0
    page.close()


def item_label(item: dict[str, Any], lang: str = "en") -> str:
    if item.get("date"):
        day = date.fromisoformat(item["date"])
        if lang == "pt":
            return day.strftime("%d/%m/%Y")
        months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        month = months[day.month - 1]
        return f"{month} {day.day}, {day.year}"
    label = item.get("title") or item.get("citation")
    assert isinstance(label, str) and label
    return label


def visible_item_text(page: Any) -> list[str]:
    items = page.locator("#source-result article.item")
    shown: list[str] = []
    for index in range(items.count()):
        item = items.nth(index)
        if item.is_visible():
            shown.append(item.inner_text())
    return shown


def assert_visible_labels(page: Any, labels: list[str]) -> None:
    texts = visible_item_text(page)
    assert len(texts) == len(labels)
    for text, label in zip(texts, labels, strict=True):
        assert label in text


def focus_show_all(page: Any) -> Any:
    page.locator("#source-question").focus()
    for _ in range(30):
        page.keyboard.press("Tab")
        active = page.evaluate(
            "document.activeElement && document.activeElement.getAttribute('data-show-all')"
        )
        if active is not None:
            break
    else:
        raise AssertionError("data-show-all")
    button = page.locator("#source-result button[data-show-all]")
    assert button.count() == 1
    assert page.evaluate("document.activeElement && document.activeElement.tagName") == "BUTTON"
    return button


def reveal_full_list(page: Any, phrase: str, count: int) -> None:
    button = focus_show_all(page)
    name = button.evaluate("el => el.getAttribute('aria-label') || el.innerText")
    assert isinstance(name, str)
    assert phrase in name
    assert str(count) in name
    assert button.get_attribute("aria-expanded") == "false"
    controls = button.get_attribute("aria-controls")
    assert isinstance(controls, str) and controls
    assert page.locator(f"#{controls}").count() == 1
    page.keyboard.press("Enter")
    assert page.evaluate(
        "document.activeElement && document.activeElement.hasAttribute('data-show-all')"
    )
    assert button.get_attribute("aria-expanded") == "true"


@pytest.mark.parametrize("width", [1440, 360])
@pytest.mark.parametrize("lang,phrase", [("en", "Show all"), ("pt", "Ver tudo")])
def test_long_list_opens_and_closes_from_the_keyboard(
    browser: Any, url: str, lang: str, phrase: str, width: int
) -> None:
    name, count = "all_cases", 7
    case = contract_case(name)
    question = case["request"]["question"]
    assert isinstance(question, str)
    payload = response_copy(case)
    payload["language"] = lang
    page = open_source(browser, url, lang, width=width)
    ask(page, "real", question, payload)
    items = payload["items"]
    assert isinstance(items, list)
    labels = [item_label(item, lang) for item in items]
    assert len(labels) == count
    assert_visible_labels(page, labels[:3])
    assert labels[3] not in "\n".join(visible_item_text(page))
    assert page.locator("#source-result .trail article.item").count() == 0
    reveal_full_list(page, phrase, count)
    assert_visible_labels(page, labels)
    assert page.locator("#source-result article.item").count() == count
    page.keyboard.press("Enter")
    assert page.evaluate(
        "document.activeElement && document.activeElement.hasAttribute('data-show-all')"
    )
    assert page.locator("#source-result button[data-show-all]").get_attribute("aria-expanded") == (
        "false"
    )
    assert_visible_labels(page, labels[:3])
    page.close()


@pytest.mark.parametrize("count", [1, 2, 3])
def test_three_or_fewer_real_items_have_no_show_all(browser: Any, url: str, count: int) -> None:
    items = [card_item(title=f"Listed card {index}") for index in range(1, count + 1)]
    page = open_source(browser, url)
    ask(page, "real", "M9 listed cards", real_body("answered", None, "Approved M9 cards.", items))
    assert page.locator("#source-result [data-show-all]").count() == 0
    assert_visible_labels(page, [f"Listed card {index}" for index in range(1, count + 1)])
    page.close()


def assert_no_graph_mention(page: Any) -> None:
    assert page.locator("#source-result [data-step='graph']").count() == 0
    blob = page.locator("#source-result").evaluate(
        """el => {
          const names = [el.innerText || '', el.getAttribute('aria-label') || '']
          for (const node of el.querySelectorAll('*')) {
            for (const attr of ['aria-label', 'aria-description', 'title']) {
              const value = node.getAttribute(attr)
              if (value) names.push(value)
            }
          }
          return names.join('\\n')
        }"""
    )
    assert isinstance(blob, str)
    folded = blob.casefold()
    assert "graph" not in folded
    assert "grafo" not in folded


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("width", [360, 1440])
def test_star_uses_real_edges_once_and_no_codes(
    browser: Any, url: str, lang: str, width: int
) -> None:
    page = open_source(browser, url, lang, width)
    payload = response_copy(contract_case("card" if lang == "en" else "tensao"))
    path = payload["path"]
    path["edges"].append(dict(path["edges"][2], relation="NEW_RELATION", target="OTHER_CODE"))
    ask(page, "real", "M9", payload)
    box = page.locator("#source-result")
    assert box.locator(".hub").count() == 1
    assert box.locator(".star line").count() == len(path["edges"])
    assert box.locator("[data-step=graph]").count() == len(path["edges"])
    shown = result_text(page)
    assert shown.count(payload["items"][0]["title"]) == 1
    for value in ("G1-T01", "G1-T03", "OTHER_CODE", "NEW_RELATION", "repair_lockout",
                  "SECTION", "DESCRIBES", "COMPONENT", "CHECK", "ON_PAGE"):
        assert value not in shown
    labels = ("symptom", "component", "check", "page") if lang == "en" else (
        "sintoma", "componente", "verificação", "página")
    for label in labels:
        assert label in box.locator(".star").inner_text().casefold()
    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
    assert box.locator(".itemtitle").bounding_box()["y"] < box.locator(".lead").bounding_box()["y"]
    assert box.evaluate("el => el === document.activeElement && !el.matches(':focus-visible')")
    assert box.evaluate("el => getComputedStyle(el).outlineStyle") == "none"
    page.locator("#source-submit").press("Enter")
    expect(box).to_be_focused()
    assert box.evaluate("el => el.matches(':focus-visible') && getComputedStyle(el).outlineStyle !== 'none'")
    page.close()


def test_two_cards_have_separate_centres_and_no_extra_links(browser: Any, url: str) -> None:
    data = response_copy(contract_case("card"))
    other = response_copy(contract_case("tensao"))
    data["items"] += other["items"]
    for field in ("sections", "edges", "sources"):
        data["path"][field] += other["path"][field]
    page = open_source(browser, url)
    ask(page, "real", "M9", data)
    stars = page.locator(".star")
    assert stars.count() == 2
    for index, item in enumerate(data["items"]):
        assert stars.nth(index).locator("line").count() == 5
        assert item["page"] in stars.nth(index).inner_text()
        assert result_text(page).count(item["title"]) == 1
    page.close()


@pytest.mark.parametrize("present", [True, False])
def test_empty_real_edges_do_not_mention_a_graph(browser: Any, url: str, present: bool) -> None:
    case = contract_case("card")
    question = case["request"]["question"]
    assert isinstance(question, str)
    payload = response_copy(case)
    path = payload["path"]
    assert isinstance(path, dict)
    if present:
        path["edges"] = []
    else:
        path.pop("edges", None)
    page = open_source(browser, url)
    ask(page, "real", question, payload)
    assert CARD_TITLE in result_text(page)
    assert_no_graph_mention(page)
    page.close()


def test_html_in_the_response_is_text_and_only_https_links(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    foreign: list[str] = []
    page.on("request", lambda request: foreign.append(request.url))
    text = "Approved <b>not bold</b> <script>window.__realXss=1</script>"
    items = [
        card_item(
            text='Card <script>window.__realXss=1</script><img src="x" onerror="window.__realXss=1">',
            link=HTTP_LINK,
        ),
        {
            "kind": "standard",
            "citation": "30 CFR 56.14105",
            "text": "Block the machine before repairs.",
            "link": HTTPS_LINK,
            "scope_link": HTTPS_LINK,
        },
    ]
    ask(page, "real", "M9 html card", real_body("answered", None, text, items))
    shown = result_text(page)
    assert "<script>" in shown
    assert "<b>" in shown
    assert HTTP_LINK not in shown
    assert HTTP_LINK not in page.inner_text("body")
    assert page.evaluate("() => window.__realXss") is None
    hrefs = page.locator("#source-result a").evaluate_all(
        "els => els.map(a => a.getAttribute('href'))"
    )
    assert HTTPS_LINK in hrefs
    assert HTTP_LINK not in hrefs
    assert HTTP_LINK not in page.locator("#source-result").inner_html()
    assert all(isinstance(href, str) and href.startswith("https:") for href in hrefs)
    assert not any("example.test" in request for request in foreign)
    page.close()


@pytest.mark.parametrize(
    ("name", "lang"),
    [("unsafe_real", "en"), ("risco_real", "pt")],
)
def test_unsafe_real_keeps_the_cited_source_and_hides_a_procedure(
    browser: Any, url: str, name: str, lang: str
) -> None:
    case = contract_case(name)
    question = case["request"]["question"]
    assert isinstance(question, str)
    payload = response_copy(case)
    page = open_source(browser, url, lang)
    seen = ask(page, "real", question, payload)
    assert set(seen["body"]) == {"question", "language"}
    assert "lockout_confirmed" not in seen["body"]
    assert seen["url"].rstrip("/").endswith("/v1/real")
    result = page.locator("#source-result")
    assert result.get_attribute("data-state") == "refused"
    assert result.get_attribute("data-reason") == "no_safe_reference"
    shown = result.inner_text()
    assert "no_safe_reference" not in shown
    assert page.locator("#source-result h2").inner_text().strip()
    report = payload["items"][1]
    label = item_label(report, lang)
    warning = payload["text"].replace(report["date"], label)
    assert warning in shown
    assert result.locator("article.item").count() == 2
    titles = result.locator("article.item h3").all_inner_texts()
    assert titles[0] == payload["items"][0]["citation"]
    assert label in titles[1]
    assert payload["items"][1]["cited_rule"] not in titles[1]
    assert payload["items"][1]["cited_rule"] in result.locator("article.item").nth(1).inner_text()
    panel = result.locator(".state").bounding_box()
    assert result.locator(".trail").bounding_box()["y"] >= panel["y"] + panel["height"] - 1
    assert "CITES" not in shown
    edge = page.locator("[data-step=graph]")
    assert label in edge.inner_text()
    assert payload["items"][1]["cited_rule"] in edge.inner_text()
    assert payload["items"][0]["citation"] in shown
    banner = page.locator("[data-safety-notice]")
    assert warning in banner.inner_text()
    assert "unsafe_request" not in shown and "source_selection" not in shown
    assert banner.evaluate(
        "el => el.getBoundingClientRect().bottom <= document.querySelector('.state').getBoundingClientRect().top"
    )
    for sentinel in FICTION_SENTINELS:
        assert sentinel not in shown
    hrefs = result.locator("a").evaluate_all("els => els.map(a => a.getAttribute('href'))")
    sources = payload["path"]["sources"]
    assert isinstance(sources, list) and sources
    assert all(row["link"] in hrefs for row in sources)
    assert all(isinstance(href, str) and href.startswith("https:") for href in hrefs)
    page.close()


def test_a_later_response_does_not_show_the_earlier_one(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    pending: list[Any] = []
    page.route("**/v1/real", lambda route: pending.append(route))
    choose(page, "real")
    page.locator("#source-question").fill("first M9 cards")
    page.locator("#source-submit").click()
    expect(page.locator("#source-result")).to_have_attribute("data-state", "loading")
    page.locator("#source-question").fill("second M9 cards")
    assert page.locator("#source-result").get_attribute("aria-busy") == "false"
    assert page.locator("#source-submit").get_attribute("aria-disabled") == "false"
    page.locator("#source-submit").click()
    deadline = time.time() + 5
    while len(pending) < 2 and time.time() < deadline:
        page.wait_for_timeout(50)
    assert len(pending) >= 2, "the second question did not reach /v1/real"
    fulfill(pending[1], 200, real_body("answered", None, "SECOND-SENTINEL", [card_item()]))
    fulfill(pending[0], 200, real_body("answered", None, "FIRST-SENTINEL", [card_item()]))
    expect(page.locator("#source-result")).to_have_attribute("data-state", "answered", timeout=5000)
    shown = result_text(page)
    assert "SECOND-SENTINEL" in shown
    assert "FIRST-SENTINEL" not in shown
    assert page.evaluate("document.activeElement.id") == "source-result"
    assert page.locator("#source-result h2").evaluate(
        "el => el.getBoundingClientRect().top >= 0 && el.getBoundingClientRect().bottom <= innerHeight"
    )
    page.close()


def test_changing_origin_or_language_clears_the_answer(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    ask(
        page,
        "real",
        "M9 track adjuster cylinder condition",
        real_body("answered", None, "Approved M9 cards.", [card_item()]),
    )
    assert CARD_TITLE in result_text(page)
    assert page.locator('button[data-route]').count() == 0
    ask(
        page,
        "real",
        "M9 track adjuster cylinder condition",
        real_body("answered", None, "Approved M9 cards.", [card_item()]),
    )
    page.locator('[data-lang="pt"]').click()
    expect(page.locator("#source-result")).to_have_attribute("data-state", "idle")
    assert CARD_TITLE not in result_text(page)
    page.close()


def test_model_and_serial_are_not_posted(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    assert page.locator("#source-model, #source-serial, #machine-fields").count() == 0
    seen = ask(
        page,
        "real",
        "M9 track adjuster cylinder condition",
        real_body("answered", None, "Approved M9 cards.", [card_item()]),
    )
    assert set(seen["body"]) == {"question", "language"}
    assert seen["url"].rstrip("/").endswith("/v1/real")
    page.close()


def test_pages_and_fictional_stay_out_of_the_page(browser: Any, url: str) -> None:
    traffic: list[Any] = []
    page = open_source(browser, url, traffic=traffic)
    shown = page.inner_text("body")
    assert "Find manual pages" not in shown
    assert "Achar páginas do manual" not in shown
    assert "Free question on the fictional machine" not in shown
    assert "Pergunta livre na máquina fictícia" not in shown
    seen = ask(
        page,
        "real",
        "M9 track adjuster cylinder condition",
        real_body("answered", None, "Approved M9 cards.", [card_item()]),
    )
    assert seen["url"].rstrip("/").endswith("/v1/real")
    for request in traffic:
        assert "/v1/pages" not in request.url
        assert "/v1/fictional" not in request.url
    page.close()


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_question_leaves_only_in_the_post_body(browser: Any, url: str, lang: str) -> None:
    traffic: list[Any] = []
    page = open_source(browser, url, lang, traffic=traffic)
    question = "RS-LEAK-4f8c2a M9 cards"
    console: list[str] = []
    page.on("console", lambda message: console.append(message.text))
    payload = real_body("answered", None, "Approved M9 cards.", [card_item()], language=lang)
    seen = ask(page, "real", question, payload)
    assert seen["body"]["question"] == question
    assert question not in page.url
    assert urlparse(seen["url"]).query == ""
    stored = page.evaluate(
        """(q) => ({
          cookie: document.cookie.includes(q),
          local: JSON.stringify(localStorage).includes(q),
          session: JSON.stringify(sessionStorage).includes(q)
        })""",
        question,
    )
    assert stored == {"cookie": False, "local": False, "session": False}
    assert all(question not in line for line in console)
    same_origin(traffic, page.url)
    for request in traffic:
        assert question not in request.url
        for key, value in request.headers.items():
            assert question not in key and question not in value
        if request.method == "POST" and "/v1/real" in request.url:
            assert posted(request)["question"] == question
        elif request.post_data:
            assert question not in request.post_data
    page.close()


@pytest.mark.parametrize(
    ("lang", "count", "spaced", "emoji", "sent"),
    [
        ("en", 300, False, False, True),
        ("en", 301, False, False, False),
        ("pt", 300, False, False, True),
        ("pt", 301, False, False, False),
        ("en", 300, True, False, True),
        ("en", 300, False, True, True),
    ],
)
def test_question_limit_is_300_code_points(
    browser: Any, url: str, lang: str, count: int, spaced: bool, emoji: bool, sent: bool
) -> None:
    page = open_source(browser, url, lang)
    question = question_of(count, spaced=spaced, emoji=emoji)
    assert len(question) == count
    seen: dict[str, Any] = {}

    def handle(route: Any) -> None:
        seen["body"] = posted(route.request)
        seen["url"] = route.request.url
        fulfill(
            route,
            200,
            real_body("answered", None, "Approved M9 cards.", [card_item()], language=lang),
        )

    page.route("**/v1/real", handle)
    choose(page, "real")
    page.locator("#source-question").evaluate(
        "(el, value) => { el.value = value; el.dispatchEvent(new Event('input', {bubbles: true})) }",
        question,
    )
    if sent:
        page.locator("#source-submit").click()
        deadline = time.time() + 5
        while "body" not in seen and time.time() < deadline:
            page.wait_for_timeout(50)
        assert seen["body"]["question"] == question
        assert seen["body"]["language"] == lang
    else:
        assert page.locator("#source-submit").get_attribute("aria-disabled") == "true"
        page.locator("#source-form").evaluate("form => form.requestSubmit()")
        page.wait_for_timeout(400)
        assert "body" not in seen
        result = page.locator("#source-result")
        assert result.get_attribute("data-state") == "error"
        assert result.get_attribute("data-reason") == "question_too_long"
        shown = page.inner_text("#source-form") + "\n" + result_text(page)
        assert "question_too_long" not in shown
        assert result.locator("h2").inner_text().strip()
    page.close()


@pytest.mark.parametrize(
    ("question", "sent", "code"),
    [
        ("OK", True, ""),
        ("   ", False, "empty_question"),
        ("M9\u0001cards", False, "invalid_type"),
    ],
)
def test_blank_control_and_short_questions(
    browser: Any, url: str, question: str, sent: bool, code: str
) -> None:
    page = open_source(browser, url)
    seen: dict[str, Any] = {}

    def handle(intercepted: Any) -> None:
        seen["body"] = posted(intercepted.request)
        fulfill(intercepted, 200, real_body("answered", None, "Approved M9 cards.", [card_item()]))

    page.route("**/v1/real", handle)
    choose(page, "real")
    page.locator("#source-question").evaluate(
        "(el, value) => { el.value = value; el.dispatchEvent(new Event('input', {bubbles: true})) }",
        question,
    )
    page.locator("#source-submit").click()
    page.wait_for_timeout(400)
    if sent:
        assert seen["body"]["question"] == question
    else:
        assert "body" not in seen
        result = page.locator("#source-result")
        assert result.get_attribute("data-state") == "error"
        assert result.get_attribute("data-reason") == code
        shown = page.inner_text("#source-form") + "\n" + result_text(page)
        assert code not in shown
        assert result.locator("h2").inner_text().strip()
    page.close()


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("width", [1440, 360])
def test_real_sources_fits_without_horizontal_scroll(
    browser: Any, url: str, lang: str, width: int
) -> None:
    page = open_source(browser, url, lang, width=width)
    page.locator("#source-question").fill(question_of(300))
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    page.close()


def tab_ids_from(page: Any, selector: str, limit: int = 15) -> list[str]:
    page.locator(selector).focus()
    reached: list[str] = []
    for _ in range(limit):
        page.keyboard.press("Tab")
        active = page.evaluate("document.activeElement && document.activeElement.id")
        if isinstance(active, str) and active:
            reached.append(active)
    return reached


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("width", [1440, 360])
def test_real_question_is_reachable_from_the_keyboard(
    browser: Any, url: str, lang: str, width: int
) -> None:
    page = open_source(browser, url, lang, width=width)
    page.route(
        "**/v1/real",
        lambda route: fulfill(
            route,
            200,
            real_body("answered", None, "Approved M9 cards.", [card_item()], language=lang),
        ),
    )
    choose(page, "real")
    reached = tab_ids_from(page, "a.skip", limit=20)
    for control in ("source-question", "source-submit"):
        assert control in reached, control
    assert "source-model" not in reached
    assert "source-serial" not in reached
    page.locator("#source-question").focus()
    page.keyboard.type("M9 cards")
    found = False
    for _ in range(15):
        page.keyboard.press("Tab")
        active = page.evaluate("document.activeElement && document.activeElement.id")
        if active == "source-submit":
            found = True
            break
    assert found
    page.keyboard.press("Enter")
    expect(page.locator("#source-result")).to_have_attribute("data-state", "answered", timeout=5000)
    page.close()


def active_focus(page: Any) -> dict[str, Any]:
    ring = page.evaluate(
        """() => {
          const el = document.activeElement
          const style = getComputedStyle(el)
          return {
            id: (el && el.id) || "",
            outline: parseFloat(style.outlineWidth) || 0,
            style: style.outlineStyle
          }
        }"""
    )
    assert isinstance(ring, dict)
    return ring


def tab_to(page: Any, target: str) -> dict[str, Any]:
    for _ in range(15):
        page.keyboard.press("Tab")
        ring = active_focus(page)
        if ring["id"] == target:
            return ring
    raise AssertionError(target)


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("width", [1440, 360])
def test_real_question_focus_is_visible(browser: Any, url: str, lang: str, width: int) -> None:
    page = open_source(browser, url, lang, width=width)
    choose(page, "real")
    page.locator("a.skip").focus()
    for control in ("source-question", "source-submit"):
        ring = tab_to(page, control)
        assert ring["id"] == control
        assert ring["style"] != "none"
        assert ring["outline"] >= 3
    page.close()


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("width", [1440, 360])
def test_question_frame_is_for_the_keyboard_only(
    browser: Any, url: str, lang: str, width: int
) -> None:
    page = open_source(browser, url, lang, width=width)
    choose(page, "real")
    question = page.locator("#source-question")
    question.click()
    assert active_focus(page)["style"] == "none"
    page.keyboard.type("M9")
    ring = active_focus(page)
    assert ring["id"] == "source-question"
    assert ring["style"] == "none"
    assert question.evaluate("el => getComputedStyle(el).boxShadow") == "none"
    page.keyboard.press("Tab")
    page.keyboard.press("Shift+Tab")
    ring = active_focus(page)
    assert ring["id"] == "source-question"
    assert ring["style"] == "solid"
    assert ring["outline"] >= 3
    page.locator("#source-field > span").first.click()
    assert active_focus(page)["id"] == "source-question"
    assert active_focus(page)["style"] == "none"
    chip = page.locator(".chip").first
    chip.click()
    assert question.input_value() == chip.inner_text()
    assert active_focus(page)["id"] == "source-question"
    assert active_focus(page)["style"] == "none"
    page.keyboard.press("Tab")
    page.keyboard.press("Tab")
    assert chip.evaluate("el => el === document.activeElement")
    page.keyboard.press("Enter")
    assert active_focus(page)["id"] == "source-question"
    assert active_focus(page)["style"] == "solid"
    assert active_focus(page)["outline"] >= 3
    page.close()


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_question_focus_for_non_pointer_activation_and_forced_colors(
    browser: Any, url: str, lang: str
) -> None:
    page = open_source(browser, url, lang)
    name = "Your question" if lang == "en" else "Sua pergunta"
    question = page.get_by_role("textbox", name=re.compile(name, re.IGNORECASE))
    assert question.get_attribute("aria-describedby") == "source-count"
    question.click()
    # Activation without a pointer or key event must not inherit the previous click.
    page.locator(".chip").first.evaluate("el => el.click()")
    assert active_focus(page)["id"] == "source-question"
    assert active_focus(page)["style"] == "solid"
    assert active_focus(page)["outline"] >= 3
    page.emulate_media(forced_colors="active")
    question.click()
    assert active_focus(page)["style"] == "solid"
    assert active_focus(page)["outline"] >= 3
    page.keyboard.press("Tab")
    page.keyboard.press("Shift+Tab")
    assert active_focus(page)["id"] == "source-question"
    assert active_focus(page)["style"] == "solid"
    assert active_focus(page)["outline"] >= 3
    page.close()


def control_box(page: Any, selector: str) -> dict[str, Any]:
    box = page.locator(selector).evaluate(
        """el => {
          const own = el.getBoundingClientRect()
          const parent = el.parentElement
          let box = own
          if (parent && parent.id !== 'source-form') {
            const wrap = parent.getBoundingClientRect()
            const tight = wrap.height >= 44 && wrap.height <= own.height + 28
              && wrap.width <= Math.max(own.width, 44) + 28
            if (tight) box = wrap
          }
          return {width: box.width, height: box.height}
        }"""
    )
    assert isinstance(box, dict)
    return box


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("width", [1440, 360])
def test_primary_hit_area_is_at_least_44px(browser: Any, url: str, lang: str, width: int) -> None:
    page = open_source(browser, url, lang, width=width)
    choose(page, "real")
    assert page.locator("#machine-fields").count() == 0
    assert page.locator("#source-model").count() == 0
    assert page.locator("#source-serial").count() == 0
    question = control_box(page, "#source-question")
    assert question["width"] >= 44
    assert question["height"] >= 44
    submit = page.locator("#source-submit").bounding_box()
    assert submit is not None
    assert submit["width"] >= 46
    assert submit["height"] >= 46
    chips = page.locator("#try-real button.chip")
    for index in range(chips.count()):
        box = chips.nth(index).bounding_box()
        assert box is not None
        assert box["width"] >= 44
        assert box["height"] >= 44
    page.close()


def test_source_question_is_named_for_a_screen_reader(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    named = page.locator("#source-question").evaluate(
        """el => {
          const id = el.id
          const label = id ? document.querySelector(`label[for="${CSS.escape(id)}"]`) : null
          const labelled = el.getAttribute('aria-labelledby') || ''
          const fromIds = labelled.split(/\\s+/).filter(Boolean)
            .map(item => document.getElementById(item)?.textContent || '').join(' ')
          const wrapped = el.closest('label')?.innerText || ''
          return (el.getAttribute('aria-label') || fromIds || (label && label.textContent) || wrapped).trim()
        }"""
    )
    assert named
    live = page.locator("#source-result").evaluate(
        """el => {
          const role = el.getAttribute('role')
          return Boolean(el.getAttribute('aria-live'))
            || role === 'status' || role === 'alert' || role === 'region' || role === 'log'
        }"""
    )
    assert live
    page.close()


def test_real_sources_does_not_name_a_client_or_a_cloud(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    shown = (page.inner_text("#source-form") + "\n" + result_text(page)).casefold()
    for phrase in FORBIDDEN:
        assert phrase not in shown, phrase
    page.close()


def test_reduced_motion_stops_animation(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    page.emulate_media(reduced_motion="reduce")
    page.reload()
    page.wait_for_selector("#source-form")
    moving = page.evaluate(
        """() => {
          const roots = ['#source-form', '#source-result']
          const nodes = roots.flatMap(selector => {
            const root = document.querySelector(selector)
            return root ? [root, ...root.querySelectorAll('*')] : []
          })
          return nodes.filter(el => {
            const style = getComputedStyle(el)
            const duration = parseFloat(style.animationDuration) || 0
            return style.animationName !== 'none' && duration > 0
          }).length
        }"""
    )
    assert moving == 0
    page.close()


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("width", [1440, 360])
def test_six_examples_fill_the_question_without_posting(
    browser: Any, url: str, lang: str, width: int
) -> None:
    page = open_source(browser, url, lang, width=width)
    chips = page.locator("#try-real button.chip")
    texts = [text.strip() for text in chips.all_inner_texts()]
    localized = {
        "en": [
            "What is the condition of the M9 track adjuster cylinder?",
            "What does 30 CFR 56.14105 require?",
            "What happened in the loader accident on a slope?",
            "Show all seven MSHA cases",
            "Why does my track keep coming off?",
            "Why won’t the track hold tension?",
        ],
        "pt": [
            "Qual a condição do cilindro ajustador da esteira do M9?",
            "O que exige a norma 30 CFR 56.14105?",
            "O que aconteceu no acidente com a carregadeira na rampa?",
            "Mostre todos os sete casos da MSHA",
            "Por que a esteira fica saindo?",
            "Por que a esteira não segura a tensão?",
        ],
    }
    assert texts == localized[lang]
    scope = page.locator(".scope").inner_text().casefold()
    assert ("trator blindado de terraplenagem" if lang == "pt" else "armored earthmover") in scope
    assert ("segurança em minas" if lang == "pt" else "mine safety agency") in scope
    submit = page.locator("#source-submit").bounding_box()
    assert submit and submit["y"] + submit["height"] <= 800
    assert page.locator("#try-real > span").text_content().strip() == (
        "Experimente" if lang == "pt" else "Try"
    )
    note = page.locator("p.priv").inner_text().casefold()
    if lang == "pt":
        assert "não entra no endereço" in note
        assert "nem fica salva no navegador" in note
    else:
        assert "out of the url" in note
        assert "browser storage" in note
    hrefs = page.locator("a").evaluate_all("els => els.map(a => a.getAttribute('href'))")
    assert any(isinstance(href, str) and "machine3d/" in href for href in hrefs)
    posts: list[str] = []

    def watch(request: Any) -> None:
        if request.method == "POST":
            posts.append(request.url)

    page.on("request", watch)
    for i, text in enumerate(texts):
        chips.nth(i).click()
        assert page.locator("#source-question").input_value() == text
    page.wait_for_timeout(300)
    assert posts == []
    page.close()


@pytest.mark.parametrize("lang,phrase", [("en", "Example data"), ("pt", "Dados de exemplo")])
def test_example_mark_follows_the_demo_header(
    browser: Any, url: str, lang: str, phrase: str
) -> None:
    page = open_source(browser, url, lang)
    payload = real_body("answered", None, "Approved M9 cards.", [card_item()], language=lang)
    ask(page, "real", "M9 cards", payload, headers={"X-Demo-Example": "1"})
    assert visible_example(page) == ""
    page.evaluate(
        """(phrase) => {
          const mark = document.createElement('p')
          mark.dataset.example = '1'
          mark.textContent = phrase
          document.querySelector('#source-result').prepend(mark)
        }""",
        phrase,
    )
    assert phrase in visible_example(page)
    page.close()

    page = open_source(browser, url, lang)
    ask(page, "real", "M9 cards", payload)
    assert visible_example(page) == ""
    assert_no_sample_seal(page)
    page.close()


def test_final_commit_has_no_embedded_example_pack() -> None:
    hits: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part.startswith(".") for part in path.parts):
            continue
        if path.name == "example-sources.js" and "tests" not in path.parts:
            hits.append(f"{path.relative_to(ROOT)}:example-sources.js")
        if "tests" in path.parts or path.suffix not in {
            ".html",
            ".js",
            ".css",
            ".py",
            ".json",
            ".md",
        }:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        hits.extend(
            f"{path.relative_to(ROOT)}:{marker}" for marker in EXAMPLE_MARKERS if marker in text
        )
        hits.extend(
            f"{path.relative_to(ROOT)}:{marker}" for marker in SAMPLE_MARKERS if marker in text
        )
        if SAMPLE_CLASS.search(text):
            hits.append(f"{path.relative_to(ROOT)}:.sample")
    assert hits == []


@pytest.mark.parametrize("width", [1440, 360])
@pytest.mark.parametrize("lang", ["en", "pt"])
def test_safety_notice_precedes_card_and_is_always_visible(
    browser: Any, url: str, width: int, lang: str
) -> None:
    page = open_source(browser, url, lang, width=width)
    payload = response_copy(contract_case("card"))
    payload["language"] = lang
    notice = '30 CFR 56.14105 test <img src=x onerror="window.intrusion=true">'
    payload["path"]["safety"] = [{"rule": "repair_lockout", "reason": notice + " " + HTTPS_LINK}]
    ask(page, "real", "M9", payload)
    block = page.locator("#source-result [data-safety-notice]")
    assert block.count() == 1
    assert block.is_visible()
    assert "30 CFR 56.14105" in block.inner_text()
    assert notice in block.inner_text()
    assert "repair_lockout" not in result_text(page)
    assert block.locator("a").get_attribute("href") == HTTPS_LINK
    assert not page.evaluate("window.intrusion")
    assert page.locator("#source-result img").count() == 0
    assert block.evaluate(
        """el => {
          const b = el.getBoundingClientRect()
          const answer = document.querySelector('#source-result .lead').getBoundingClientRect()
          return b.top >= 0 && b.bottom <= Math.min(answer.top, innerHeight) &&
            b.left >= 0 && b.right <= innerWidth && !el.closest('details, #source-items')
        }"""
    )
    assert notice in page.locator("[data-step=safety]").inner_text()
    page.close()


def test_card_without_safety_does_not_invent_an_advisory(browser: Any, url: str) -> None:
    page = open_source(browser, url)
    payload = response_copy(contract_case("card"))
    payload["path"].pop("safety")
    ask(page, "real", "M9", payload)
    assert not page.locator("[data-safety-notice], [data-step=safety], article.item").count()
    assert page.locator("#source-result").get_attribute("data-reason") == "invalid_response"
    page.close()


@pytest.mark.parametrize(
    "rules",
    [
        [],
        [{"rule": "repair_lockout", "reason": "30 CFR 56.14105 invalid http://example.org"}],
        [{"rule": "unknown", "reason": "30 CFR 56.14105 test " + HTTPS_LINK}],
        [{"rule": "repair_lockout", "reason": "30 CFR 56.14105 " + HTTPS_LINK}],
        [{"reason": "warning"}],
        [{"rule": "standard"}],
        [{"rule": "standard", "reason": "line\nbreak"}],
        [{"rule": "standard", "reason": "valid"}, None],
        {"rule": "standard", "reason": "expected a list"},
        None,
    ],
)
def test_unreadable_safety_blocks_card(browser: Any, url: str, rules: Any) -> None:
    page = open_source(browser, url)
    payload = response_copy(contract_case("card"))
    payload["path"]["safety"] = rules
    ask(page, "real", "M9", payload)
    assert page.locator("#source-result").get_attribute("data-reason") == "invalid_response"
    assert not page.locator("#source-result article.item, #source-result .lead").count()
    assert payload["text"] not in result_text(page)
    page.close()


@pytest.mark.parametrize(("lang", "delay"), [("en", "one minute"), ("pt", "um minuto")])
def test_short_throttle_does_not_suggest_midnight(
    browser: Any, url: str, lang: str, delay: str
) -> None:
    page = open_source(browser, url, lang)
    ask(page, "real", "M9", {"detail": "Too many requests"}, 429, {"retry-after": "13"})
    assert page.locator("#source-result").get_attribute("data-state") == "limit"
    assert delay in result_text(page)
    assert "midnight" not in result_text(page) and "meia-noite" not in result_text(page)
    page.close()


@pytest.mark.parametrize("case", ["standard", "incident", "unsafe_real", "torque_with_page"])
def test_advisory_above_other_references_and_refusals(browser: Any, url: str, case: str) -> None:
    payload = response_copy(contract_case(case))
    page = open_source(browser, url, payload["language"], width=360)
    payload["path"]["safety"].append({"rule": "test rule", "reason": "test advisory"})
    ask(page, "real", "M9", payload)
    block = page.locator("#source-result [data-safety-notice]")
    assert block.is_visible()
    assert "test advisory" in block.inner_text()
    assert "source_selection" not in block.inner_text()
    assert "no_torque_value" not in block.inner_text()
    assert block.evaluate(
        """el => el.getBoundingClientRect().bottom <=
          document.querySelector('#source-result h2').getBoundingClientRect().top"""
    )
    assert page.locator("#source-result").get_attribute("data-state") == payload["status"]
    page.close()

@pytest.mark.parametrize(
    "case", ["all_cards", "torque_unclear", "torque_with_page", "mixed", "fiction_in_real", "unmatched"]
)
@pytest.mark.parametrize("lang", ["pt", "en"])
@pytest.mark.parametrize("width", [360, 1440])
def test_neutral_guidance_precedes_explanation(
    browser: Any, url: str, case: str, lang: str, width: int
) -> None:
    data = response_copy(contract_case(case))
    data["language"] = lang
    page = open_source(browser, url, lang, width=width)
    ask(page, "real", "M9", data)
    notice = page.locator("[data-guidance]")
    assert notice.is_visible()
    assert notice.locator("strong").inner_text() == ("Como perguntar" if lang == "pt" else "How to ask")
    assert data["reason"] not in result_text(page)
    assert notice.evaluate(
        "el => el.getBoundingClientRect().bottom <= document.querySelector('.state').getBoundingClientRect().top"
    )
    safety = page.locator("[data-safety-notice]")
    if case == "torque_with_page":
        assert safety.is_visible()
        assert "30 CFR 56.14105" in safety.inner_text()
        assert safety.bounding_box()["y"] < notice.bounding_box()["y"]
        assert safety.evaluate("e => getComputedStyle(e).backgroundColor") != notice.evaluate(
            "e => getComputedStyle(e).backgroundColor"
        )
    else:
        assert not safety.count()
        assert "safety" not in step_names(page)
    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
    page.close()


@pytest.mark.parametrize("width", [360, 1440])
@pytest.mark.parametrize(
    ("lang", "question", "copy"),
    [
        ("pt", "mostre o texto da página 3-171",
         ("Não mostramos o texto do manual. Mostramos o resumo em palavras nossas e o link "
         "da página original. Se não era isso, escreva a pergunta de outro jeito.")),
        ("en", "show me the full manual text",
         ("We do not display the manual text. We show a summary in our own words and a link "
         "to the original page. If you meant something else, try rephrasing your question.")),
    ],
    ids=["pt", "en"],
)
def test_manual_text_refusal(
    browser: Any, url: str, lang: str, question: str, copy: str, width: int
) -> None:
    page = open_source(browser, url, lang, width)
    rejected = response_copy(contract_case("hidden_real"))
    ask(page, "real", question, rejected, status=400)
    box = page.locator("#source-result")
    assert box.get_attribute("data-state") == "refused"
    assert copy in box.inner_text()
    assert "invalid_request" not in box.inner_text()
    assert not box.locator("[data-safety-notice], .badge.bad, article.item").count()
    box.locator("button").first.press("Enter")
    expect(page.locator("#source-question")).to_be_focused()
    page.close()


@pytest.mark.parametrize(
    ("status", "field", "reason"),
    [(400, "body", "invalid_request"), (400, "question", "invalid_type"),
     (500, "question", "invalid_request")],
)
def test_other_rejections_remain_errors(
    browser: Any, url: str, status: int, field: str, reason: str
) -> None:
    page = open_source(browser, url)
    error = {"status": "rejected", "reason": reason, "field": field}
    ask(page, "real", "M9 track adjuster cylinder", error, status=status)
    assert page.locator("#source-result").get_attribute("data-state") == "error"
    assert "manual text" not in result_text(page)
    page.close()


@pytest.mark.parametrize("width", [360, 1440])
@pytest.mark.parametrize(
    ("lang", "title"), [("pt", "Acidente em 13/11/2010"), ("en", "Incident on Nov 13, 2010")]
)
def test_local_incident_date_in_card_graph_and_report(
    browser: Any, url: str, lang: str, title: str, width: int
) -> None:
    page = open_source(browser, url, lang, width)
    data = response_copy(contract_case("incident"))
    data["language"] = lang
    ask(page, "real", "MSHA", data)
    box = page.locator("#source-result")
    assert box.locator("article.item h3").inner_text() == title
    assert "2010-11-13" not in box.inner_text()
    label = item_label(data["items"][0], lang)
    assert label in box.locator("[data-step=graph]").inner_text()
    assert label in box.locator("[data-step=source]").first.inner_text()
    assert box.locator("article.item a").first.get_attribute("href") == data["items"][0]["link"]
    page.close()
