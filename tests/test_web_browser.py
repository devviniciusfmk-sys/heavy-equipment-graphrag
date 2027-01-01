"""The demo page in a real browser.

Skipped unless Playwright is available: uv run --with playwright pytest tests/test_web_browser.py
"""

import re
import socket
import threading
import time
from collections.abc import Iterator
from typing import Any

import pytest
import uvicorn
from webdemo.record import load_catalog
from webdemo.server import create_demo_app

sync_api: Any

QUESTIONS = load_catalog()["questions"]
DANGER = QUESTIONS[0]["en"] + " The machine is still running and nobody has shut it down."
VIEWPORTS = [(1440, 960), (360, 800)]
# (question, version) pairs that show nothing until the lockout is declared.
GATED = [
    ("slow-swing", "px210-4200"),
    ("slow-swing", "px210-5200"),
    ("cooling-tool", "px210-4200"),
    ("cooling-tool", "px210-5200"),
    ("track-tension", "pd90-7999"),
    ("track-tension", "pd90-8210"),
]
DECLARATION = "The machine is shut down, locked out and depressurised."
# Anything only an answer to one of those pairs states.
ANSWER_DATA = re.compile(
    r"\d\s*(N·m|kPa|psi|lb-ft)|PX-7731|PX-1011|PD-1507|coolant tester|seal driver|track pump"
    r"|worn swing seal|low coolant|stretched track",
    re.IGNORECASE,
)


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
    # Assertion helpers use the same API, only after the browser fixture has started.
    global sync_api
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def settled(page: Any) -> None:
    # The film can keep a media request open long after the answer is rendered.
    page.wait_for_selector('#result[aria-busy="false"]')


def assert_no_data(page: Any) -> None:
    shown = page.inner_text("#result").replace("\u00a0", " ")
    assert not ANSWER_DATA.search(shown), shown
    for selector in (".path ol .node", ".lines", ".source .heading"):
        assert page.locator(f"#result {selector}").count() == 0, selector


def assert_waiting(page: Any) -> None:
    """The declaration is on screen, empty, and nothing it guards is."""
    settled(page)
    box = page.locator("#lockout-confirmed")
    sync_api.expect(box).to_be_visible()
    sync_api.expect(box).not_to_be_checked()
    sync_api.expect(page.locator("#show-answer")).to_be_visible()
    sync_api.expect(page.locator("#show-answer")).to_be_disabled()
    assert_no_data(page)


def confirm(page: Any) -> None:
    assert_waiting(page)
    page.check("#lockout-confirmed")
    sync_api.expect(page.locator("#show-answer")).to_be_enabled()
    page.click("#show-answer")
    page.wait_for_selector("#result .path ol .node")
    settled(page)


def confirm_if_gated(page: Any, question_id: str) -> None:
    """Exactly the six pairs ask for the declaration; any other pair must not."""
    settled(page)
    if (question_id, page.locator("#machine").input_value()) in GATED:
        confirm(page)
    else:
        sync_api.expect(page.locator("#lockout-confirmed")).to_be_hidden()


def open_page(browser: Any, url: str, size: tuple[int, int] = (1440, 960)) -> tuple[Any, list[Any]]:
    page = browser.new_page(viewport={"width": size[0], "height": size[1]})
    sent: list[Any] = []
    page.on("request", lambda r: sent.append(r.post_data_json) if r.method == "POST" else None)
    page.goto(url)
    page.wait_for_selector("#result article")
    return page, sent


@pytest.mark.parametrize("lang", ["", "?lang=pt"])
@pytest.mark.parametrize("button", [".ask", "#compare"])
def test_typed_question_is_not_sent_and_shows_no_value(
    browser: Any, url: str, lang: str, button: str
) -> None:
    page, sent = open_page(browser, url + lang)
    sent.clear()
    page.fill("#question", DANGER)
    page.click(button)
    settled(page)
    shown = page.inner_text("#result")
    expected = (
        "Aqui, só as perguntas prontas são respondidas."
        if lang else "Only the preset questions are answered here."
    )
    assert expected in shown
    assert "N·m" not in shown and "kPa" not in shown
    assert not sent
    page.close()


@pytest.mark.parametrize("action", ["machine", "compare"])
def test_what_is_sent_is_the_text_on_screen(browser: Any, url: str, action: str) -> None:
    page, sent = open_page(browser, url)
    page.fill("#question", QUESTIONS[4]["en"])
    sent.clear()
    if action == "machine":
        page.select_option("#machine", "px210-5200")
    else:
        page.click("#compare")
    settled(page)
    assert sent and {request["question_id"] for request in sent} == {QUESTIONS[4]["id"]}
    if action == "compare":
        assert page.inner_text(".pairtitle") == QUESTIONS[4]["en"]
    page.close()


@pytest.mark.parametrize(
    ("lang", "live", "saved"), [("", "Live", "Recorded"), ("?lang=pt", "Ao vivo", "Gravado")]
)
def test_answers_say_whether_they_are_live_or_recorded(
    browser: Any, url: str, lang: str, live: str, saved: str
) -> None:
    page, _ = open_page(browser, url + lang)
    assert page.text_content(".tag.mode") == live
    page.route("**/v1/ask", lambda route: route.fulfill(status=503, body=""))
    page.click(".ask")
    page.wait_for_selector("#result .alert")
    assert page.text_content(".tag.mode") == saved
    page.close()


@pytest.mark.parametrize("size", VIEWPORTS)
@pytest.mark.parametrize("lang", ["", "?lang=pt"])
def test_each_answer_leads_to_its_graph_and_marked_source(
    browser: Any, url: str, size: tuple[int, int], lang: str
) -> None:
    page, _ = open_page(browser, url + lang, size)
    for index, question in enumerate(QUESTIONS):
        page.select_option("#machine", question["version"])
        settled(page)
        if not page.is_visible("#choices"):
            page.click("#presets summary")
        page.locator(f'#choices button[data-question="{question["id"]}"]').click()
        settled(page)
        confirm_if_gated(page, question["id"])
        assert_answer_order_and_source(page, index)
        assert page.evaluate("document.documentElement.scrollWidth") <= size[0]
    page.close()


@pytest.mark.parametrize("size", VIEWPORTS)
@pytest.mark.parametrize("lang", ["", "?lang=pt"])
def test_recorded_answer_keeps_the_same_path_and_source_order(
    browser: Any, url: str, size: tuple[int, int], lang: str
) -> None:
    page, _ = open_page(browser, url + lang, size)
    page.route("**/v1/ask", lambda route: route.fulfill(status=503, body=""))
    page.click(".ask")
    page.wait_for_selector("#result .alert")
    assert_answer_order_and_source(page, "recorded")
    page.close()


def assert_answer_order_and_source(page: Any, case: object) -> None:
    article = page.locator("#result article")
    assert article.locator(".path ol .node").count(), case
    assert article.locator(".excerpt").count() == 0
    assert article.evaluate("""el => {
        const order = ['.safety', '.answer', '.lines', '.path', '.source']
        const nodes = order.map(selector => el.querySelector(selector))
        return nodes.every((node, i) => node && (i === 0 ||
            (nodes[i-1].compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING)))
    }"""), case
    proof = article.locator(".source mark")
    if case == 5:
        assert "does not name" in article.inner_text() or "não traz" in article.inner_text()
    else:
        assert proof.count() > 0, case
    text = article.inner_text().replace("\xa0", " ")
    for value in re.findall(r"\d+ (?:N·m|kPa)", article.locator(".answer").inner_text().replace("\xa0", " ")):
        assert text.count(value) == 2, case
        assert any(value in line for line in proof.all_inner_texts()), case


def test_index_name_follows_the_language(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url)
    for lang, name in (("pt", "Páginas"), ("en", "Pages")):
        page.click(f'[data-lang="{lang}"]')
        assert page.get_attribute("nav.index", "aria-label") == name
    page.close()


@pytest.mark.parametrize("lang", ["", "?lang=pt"])
def test_home_links_to_the_seven_steps_in_the_same_language(browser: Any, url: str, lang: str) -> None:
    page, _ = open_page(browser, url + lang)
    assert page.locator("#how, .steps").count() == 0
    links = page.locator("a[data-page]").evaluate_all("all => all.map(a => a.getAttribute('href'))")
    assert links and all(("?lang=pt" in href) == bool(lang) for href in links)
    page.click('nav.index a[data-page="how.html"]')
    assert page.url == url + "how.html" + lang
    titles = page.locator(".pipeline li h2").all_text_contents()
    assert titles == (
        ["Pergunta", "Busca", "Conferir o pedido", "Foco", "Conferir as fontes", "Montagem", "Conferência"]
        if lang else
        ["Question", "Search", "Check the request", "Focus", "Check the sources", "Draft", "Verification"]
    )
    page.close()


@pytest.mark.parametrize(("lang", "translated"), [("", False), ("?lang=pt", True)])
def test_safety_notice_keeps_the_original_and_marks_the_translation(
    browser: Any, url: str, lang: str, translated: bool
) -> None:
    page, _ = open_page(browser, url + lang)
    assert page.inner_text('#result article .safety p[lang="en"]') == "Safety: hydraulic lockout."
    assert page.locator("#result article .safety .translation").all_inner_texts() == (
        ["Tradução: Segurança: bloqueio hidráulico."] if translated else []
    )
    page.close()


def choose(page: Any, question_id: str) -> None:
    if not page.is_visible("#choices"):
        page.click("#presets summary")
    page.locator(f'#choices button[data-question="{question_id}"]').click()
    settled(page)


@pytest.mark.parametrize(
    ("question_id", "name"), [("slow-swing", "PX-7731-C"), ("cooling-tool", "coolant tester")]
)
def test_part_and_tool_questions_lead_with_what_was_asked(
    browser: Any, url: str, question_id: str, name: str
) -> None:
    page, _ = open_page(browser, url)
    choose(page, question_id)
    confirm_if_gated(page, question_id)
    assert name in page.inner_text("#result p.answer")
    last = page.locator("#result .path ol .node").last.inner_text()
    assert name.replace("-", " ").casefold() in last.replace("-", " ").casefold()
    for mark in page.locator("#result mark").all_inner_texts():
        assert name in mark
    page.close()


@pytest.mark.parametrize(
    ("question_id", "verdict"),
    [("swing-seal", "Different between versions"), ("return-filter", "Same in both versions")],
)
def test_comparison_shows_both_values_together_on_a_phone(
    browser: Any, url: str, question_id: str, verdict: str
) -> None:
    page, _ = open_page(browser, url, (360, 800))
    page.click("#presets summary")
    choose(page, question_id)
    page.click("#compare")
    settled(page)
    assert verdict.casefold() in page.inner_text(".summary h3").casefold()
    page.locator(".summary").scroll_into_view_if_needed()
    values = page.locator(".summary dd").all()
    assert len(values) == (1 if question_id == "return-filter" else 2)
    assert page.locator(".summary dt").count() == 2
    shown = page.inner_text("#result").replace("\xa0", " ")
    for value in values:
        metric = value.inner_text().replace("\xa0", " ").split(" (")[0]
        assert shown.count(metric) == 2

        box = value.bounding_box()
        assert box and 0 <= box["y"] and box["y"] + box["height"] <= 800
    page.close()


def test_shared_tool_pressure_is_stated_once_and_cited_once(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url, (390, 844))
    choose(page, "cooling-tool")
    page.click("#compare")
    assert_waiting(page)
    confirm(page)
    shown = page.inner_text("#result").replace("\xa0", " ")
    assert shown.count("100 kPa") == 2
    assert "100 kPa" in page.inner_text(".summary").replace("\xa0", " ")
    assert page.locator("#result .cite").count() == 1
    assert all(serial in page.inner_text(".cite") for serial in ("4200", "5200"))
    page.close()


def test_relations_are_readable_on_a_phone(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url + "?lang=pt", (360, 800))
    edge = page.locator("#result .path ol .edge").first
    assert edge.inner_text().strip() == "indica"
    assert edge.evaluate("node => parseFloat(getComputedStyle(node).fontSize)") >= 12
    page.close()


def test_a_changed_question_is_flagged_until_asked_again(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url)
    assert not page.is_visible("#stale")
    page.fill("#question", "Another question")
    page.click('[data-lang="pt"]')
    assert QUESTIONS[0]["pt"] in page.inner_text("#stale")
    page.click(".ask")
    settled(page)
    assert not page.is_visible("#stale")
    page.close()


@pytest.mark.parametrize("text", ["", "ab"])
def test_a_short_question_asks_for_more(browser: Any, url: str, text: str) -> None:
    page, sent = open_page(browser, url)
    sent.clear()
    page.fill("#question", text)
    page.click(".ask")
    settled(page)
    assert "3 to 500 characters" in page.inner_text("#result")
    assert not sent
    page.close()


def test_a_rate_limit_is_not_reported_as_an_outage(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url)
    page.route("**/v1/ask", lambda route: route.fulfill(status=429, body=""))
    page.click(".ask")
    page.wait_for_selector("#result .alert")
    shown = page.inner_text("#result .alert")
    assert "Too many requests" in shown and "Recorded example" in shown
    assert "unavailable" not in shown
    page.close()


@pytest.mark.parametrize("width", [320, 360, 841, 1440])
@pytest.mark.parametrize("lang", ["", "?lang=pt"])
def test_nothing_spills_sideways(browser: Any, url: str, width: int, lang: str) -> None:
    page, _ = open_page(browser, url + lang, (width, 900))
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert page.locator("#result .row").evaluate("row => row.scrollWidth <= row.clientWidth")
    page.close()


def test_the_changed_question_notice_is_announced_once(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url)
    assert page.locator('[role="status"] > #stale').count() == 1
    page.evaluate("""() => {
        window.writes = 0
        new MutationObserver(list => { window.writes += list.filter(m => m.type === 'childList').length })
            .observe(document.getElementById('stale'), { childList: true })
    }""")
    page.locator("#question").press_sequentially(" and more")
    assert page.evaluate("window.writes") == 1
    page.close()


@pytest.mark.parametrize("lang", ["", "?lang=pt"])
def test_wider_text_spacing_does_not_spill_sideways(browser: Any, url: str, lang: str) -> None:
    page, _ = open_page(browser, url + lang, (360, 800))
    page.add_style_tag(content="*{line-height:1.5!important;letter-spacing:.12em!important;"
                       "word-spacing:.16em!important}p{margin-bottom:2em!important}")
    assert page.evaluate("document.documentElement.scrollWidth") <= 360
    page.close()


@pytest.mark.parametrize("width", [360, 600, 840])
def test_the_machine_list_is_easy_to_tap(browser: Any, url: str, width: int) -> None:
    page, _ = open_page(browser, url, (width, 900))
    assert page.locator("#machine").bounding_box()["height"] >= 44
    page.close()


@pytest.mark.parametrize("size", [(360, 800), (1440, 900)])
@pytest.mark.parametrize(
    ("lang", "href"),
    [("", "mailto:vinicius@ambern.dev?subject=Service%20manuals%20demo"),
     ("?lang=pt", "mailto:vinicius@ambern.dev?subject=Demonstra%C3%A7%C3%A3o%20com%20manual")],
)
def test_the_invitation_follows_the_language(
    browser: Any, url: str, size: tuple[int, int], lang: str, href: str
) -> None:
    page, _ = open_page(browser, url + lang, size)
    links = page.locator("a.talk")
    assert links.count() == 1
    assert [link.get_attribute("href") for link in links.all()] == [href]
    assert all(link.bounding_box()["height"] >= 44 for link in links.all())
    assert page.locator("#result .source mark").count()
    assert page.locator(".output #compare").count() == 1
    assert page.locator("#result").evaluate(
        "el => Boolean(el.compareDocumentPosition(document.querySelector('a.talk')) & 4)"
    )
    page.click(f'[data-lang="{"en" if lang else "pt"}"]')
    assert links.first.get_attribute("href") != href
    page.close()


def test_an_english_question_is_marked_as_english_on_the_portuguese_page(
    browser: Any, url: str
) -> None:
    page, _ = open_page(browser, url + "?lang=pt")
    page.route("**/v1/ask", lambda route: route.fulfill(status=503, body=""))
    page.click(".ask")
    page.wait_for_selector("#result .recording")
    assert page.get_attribute("#result .recording span", "lang") == "en"
    page.fill("#question", QUESTIONS[0]["en"])
    assert page.get_attribute("#question", "lang") == "en"
    page.fill("#question", QUESTIONS[0]["pt"])
    assert page.get_attribute("#question", "lang") is None
    page.close()


@pytest.mark.parametrize("loads", [True, False])
def test_the_missing_name_note_needs_the_section_text(
    browser: Any, url: str, loads: bool
) -> None:
    page, _ = open_page(browser, url)
    if not loads:
        page.route("**/v1/sections/*", lambda route: route.fulfill(status=503, body=""))
    choose(page, "cooling-tool")
    confirm_if_gated(page, "cooling-tool")
    assert ("does not name it" in page.inner_text("#result")) is loads
    page.close()


@pytest.mark.parametrize("text", ["", "ab"])
def test_no_changed_notice_before_a_question_was_answered(
    browser: Any, url: str, text: str
) -> None:
    page, _ = open_page(browser, url)
    page.fill("#question", text)
    page.click(".ask")
    settled(page)
    page.fill("#question", "Another question")
    assert not page.is_visible("#stale")
    page.close()


@pytest.mark.parametrize("width", [320, 360, 1440])
@pytest.mark.parametrize("lang", ["", "?lang=pt"])
def test_the_code_link_is_easy_to_tap(browser: Any, url: str, width: int, lang: str) -> None:
    page, _ = open_page(browser, url + lang, (width, 900))
    box = page.locator('#nav a[data-pt="Código"]').bounding_box()
    assert box["width"] >= 44 and box["height"] >= 44
    page.close()


@pytest.mark.parametrize("size", [(360, 800), (1440, 900)])
@pytest.mark.parametrize("lang", ["", "?lang=pt"])
def test_the_3d_machine_is_reachable_and_keeps_the_language(
    browser: Any, url: str, size: tuple[int, int], lang: str
) -> None:
    page, _ = open_page(browser, url + lang, size)
    # The header offers immediate access. The scene follows the film.
    shortcut = page.locator('#nav a[data-page="machine3d/"]')
    scene_link = page.locator("a.machine3d")
    assert shortcut.get_attribute("href") == scene_link.get_attribute("href")
    for link in (shortcut, scene_link):
        if link is scene_link:
            link.scroll_into_view_if_needed()
        box = link.bounding_box()
        assert box["height"] >= 44 and 0 <= box["y"] <= size[1] - box["height"]
    scene_link.click()
    page.wait_for_selector("#parts [data-key]", state="attached")
    assert page.url.endswith("machine3d/" + lang)
    page.click('nav.index a[data-page="../"]')
    page.wait_for_selector("#result article")
    assert page.url == url + lang
    page.close()


INTERNAL_ID = re.compile(
    r"\b(spec|fault|cause|procedure|tool|part|symptom|safety|component):\S|[a-z0-9]+-[a-z0-9-]+#[a-z]"
)


def readable(page: Any) -> str:
    """Everything on the page, open or closed, that a reader can reach."""
    page.eval_on_selector_all("details", "all => all.forEach(d => d.open = true)")
    text = str(page.inner_text("body"))
    assert not INTERNAL_ID.search(text), INTERNAL_ID.search(text)
    return text


@pytest.mark.parametrize("lang", ["", "?lang=pt"])
def test_no_internal_id_on_any_screen(browser: Any, url: str, lang: str) -> None:
    page, _ = open_page(browser, url + lang)
    models = {
        version["id"]: machine["model"]
        for machine in load_catalog()["machines"]
        for version in machine["versions"]
    }

    def show(version: str) -> None:
        expected = [q["id"] for q in QUESTIONS if models[version] in q["models"]]
        page.select_option("#machine", version)
        page.wait_for_function(
            """ids => [...document.querySelectorAll('#choices button')].map(b => b.dataset.question).join() === ids.join()""",
            arg=expected,
        )
        settled(page)

    for version in models:
        show(version)
        readable(page)
        # A machine change can land on a gated question; its answer is read too.
        asked = page.input_value("#question")
        current = next(q["id"] for q in QUESTIONS if asked in (q["en"], q["pt"]))
        confirm_if_gated(page, current)
        readable(page)
    # Each question is opened from a machine that lists it. The click keeps that machine.
    for question in QUESTIONS:
        show(question["version"])
        if not page.is_visible("#choices"):
            page.click("#presets summary")
        page.locator(f'#choices button[data-question="{question["id"]}"]').click()
        settled(page)
        readable(page)
        if (question["id"], page.locator("#machine").input_value()) in GATED:
            confirm(page)
            readable(page)
    last = QUESTIONS[-1]["id"]
    page.click("#compare")
    settled(page)
    readable(page)
    confirm_if_gated(page, last)
    readable(page)
    for path in ("how.html", "evaluation.html"):
        page.goto(url + path + lang)
        page.wait_for_load_state("networkidle")
        readable(page)
    page.close()


def test_values_are_shown_with_converted_us_units(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url)
    answer = page.inner_text("#result .answer").replace("\u00a0", " ")
    assert "210 N·m (155 lb-ft, converted)" in answer
    assert page.text_content("#result .safety .signal") == "WARNING"
    pressure = page.evaluate("import('./base.js').then(b => b.measured('2400 kPa')[2].textContent)")
    assert pressure.replace("\u00a0", " ") == "(348 psi, converted)"
    page.close()


def test_the_real_case_is_in_one_language_at_a_time(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url)
    assert page.locator(".case").count() == 0
    page.locator('nav.index a[data-page="real-sources.html"]').click()
    page.wait_for_selector("#source-question")
    assert page.locator(".case:visible h2").text_content() == "Real-world reference"
    assert "does not answer questions about the M9" not in page.inner_text(".case:visible")
    assert "no affiliation" in page.inner_text(".case:visible")
    assert page.locator(".case:visible a").count() == 3
    page.click('[data-lang="pt"]')
    assert page.locator(".case:visible h2").text_content() == "Referência no mundo real"
    assert page.locator(".case:visible").count() == 1
    assert "Não há vínculo" in page.inner_text(".case:visible")
    assert page.locator(".case:visible a").count() == 3
    page.close()


def test_a_load_error_speaks_one_language(browser: Any, url: str) -> None:
    for query, expected in (
        ("", "The demo could not load."),
        ("?lang=pt", "A demonstração não carregou."),
    ):
        page = browser.new_page()
        page.route("**/catalog.json", lambda route: route.abort())
        page.goto(url + query)
        sync_api.expect(page.locator("#result")).to_have_text(expected)
        page.close()


@pytest.mark.parametrize("lang", ["", "?lang=pt"])
def test_choosing_a_preset_keeps_a_serial_that_accepts_it(browser: Any, url: str, lang: str) -> None:
    """PD-90 8210 already accepts these questions. The click must not change serial."""
    page, _ = open_page(browser, url + lang)
    page.select_option("#machine", "pd90-8210")
    settled(page)
    for question_id in ("track-tension", "return-filter"):
        choose(page, question_id)
        confirm_if_gated(page, question_id)
        assert page.locator("#machine").input_value() == "pd90-8210"
        assert "8210" in page.inner_text("#result")
        assert "7999" not in page.inner_text("#result .answer")
        assert "PL-150" not in page.inner_text("#result .answer")
    page.close()


def test_a_machine_offers_only_its_questions(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url)
    numbers = page.locator("#choices button span")
    assert numbers.all_text_contents() == ["01", "02", "03", "04", "05"]
    assert page.title() == page.locator("h1").inner_text()
    page.select_option("#machine", "pd90-8210")
    settled(page)
    offered = page.locator("#choices button").evaluate_all("all => all.map(b => b.dataset.question)")
    assert offered == ["track-tension", "sprocket-nut", "return-filter"]
    assert numbers.all_text_contents() == ["01", "02", "03"]
    assert "another question" in page.locator("#status").inner_text().casefold()
    page.click('[data-lang="pt"]')
    page.select_option("#machine", "pl150-2600")
    settled(page)
    offered = page.locator("#choices button").evaluate_all("all => all.map(b => b.dataset.question)")
    assert offered == ["return-filter"]
    assert numbers.all_text_contents() == ["01"]
    assert page.title() == page.locator("h1").inner_text()
    assert page.locator("#preset-count").inner_text() == "01"
    assert "outra pergunta" in page.locator("#status").inner_text().casefold()
    page.close()


@pytest.mark.parametrize(
    ("lang", "label"), [("", "Repair procedure"), ("?lang=pt", "Procedimento")]
)
@pytest.mark.parametrize("question_id", ["track-tension", "sprocket-nut"])
def test_the_value_section_leads_and_the_other_is_the_procedure(
    browser: Any, url: str, lang: str, label: str, question_id: str
) -> None:
    page, _ = open_page(browser, url + lang)
    # Both PD-90 serials accept the question. Choosing it must not leave 8210.
    page.select_option("#machine", "pd90-7999")
    settled(page)
    choose(page, question_id)
    confirm_if_gated(page, question_id)
    page.select_option("#machine", "pd90-8210")
    confirm_if_gated(page, question_id)
    page.wait_for_function(
        """() => {
          const result = document.querySelector('#result')
          return result && result.getAttribute('aria-busy') === 'false' && result.innerText.includes('serial 8210')
        }"""
    )
    headings = page.locator("#result .source .heading").all_inner_texts()
    assert headings[-1] == label
    assert "before serial 8000" not in headings[0]
    assert page.locator("#result .source mark").count()
    page.close()


def ask_gated(page: Any, question_id: str, version: str) -> None:
    page.select_option("#machine", version)
    settled(page)
    choose(page, question_id)


def declared(sent: list[Any]) -> list[Any]:
    """The requests that carried the declaration."""
    return [request for request in sent if request.get("lockout_confirmed", False) is not False]


def fits_width(page: Any, width: int) -> None:
    assert page.evaluate("document.documentElement.scrollWidth") <= width


@pytest.mark.parametrize("size", VIEWPORTS)
@pytest.mark.parametrize("lang", ["", "?lang=pt"])
@pytest.mark.parametrize(("question_id", "version"), GATED)
def test_a_gated_pair_shows_nothing_until_declared_and_asked(
    browser: Any, url: str, question_id: str, version: str, lang: str, size: tuple[int, int]
) -> None:
    page, sent = open_page(browser, url + lang, size)
    sent.clear()
    ask_gated(page, question_id, version)
    assert_waiting(page)
    fits_width(page, size[0])
    label = page.eval_on_selector(
        "#lockout-confirmed", "box => [...box.labels].map(l => l.innerText).join(' ').trim()"
    )
    reason = page.locator("#lockout-reason")
    assert reason.is_visible()
    assert reason.inner_text() == (
        "Esta pergunta pede confirmação porque tem uma palavra que o motor não conhece."
        if lang else "This one asks first because it has a word the engine does not know."
    )
    description = page.get_attribute("#lockout-confirmed", "aria-describedby")
    assert description.split() == ["lockout-context", "lockout-reason", "lockout-why", "lockout-demo"]
    button = page.inner_text("#show-answer").strip()
    if lang:
        assert label != DECLARATION and re.search("despressuriz", label, re.IGNORECASE), label
        assert button and button.casefold() != "show the answer"
    else:
        assert label == DECLARATION
        assert button.casefold() == "show the answer"
    # Ticking alone sends nothing and shows nothing.
    page.check("#lockout-confirmed")
    sync_api.expect(page.locator("#show-answer")).to_be_enabled()
    assert_no_data(page)
    assert not declared(sent)
    page.click("#show-answer")
    page.wait_for_selector("#result .path ol .node")
    settled(page)
    assert declared(sent) == [sent[-1]]
    assert sent[-1]["lockout_confirmed"] is True
    assert sent[-1]["question_id"] == question_id
    assert set(sent[-1]) == {"question_id", "machine", "lockout_confirmed"}
    assert ANSWER_DATA.search(page.inner_text("#result").replace("\u00a0", " "))
    fits_width(page, size[0])
    page.close()


@pytest.mark.parametrize("answered", [False, True], ids=["ticked", "answered"])
@pytest.mark.parametrize("change", ["question", "language", "serial", "machine", "compare", "ask"])
def test_every_change_clears_the_declaration(
    browser: Any, url: str, change: str, answered: bool
) -> None:
    page, sent = open_page(browser, url)
    ask_gated(page, "slow-swing", "px210-4200")
    if answered:
        confirm(page)
    else:
        assert_waiting(page)
        page.check("#lockout-confirmed")
    sent.clear()
    if change == "question":
        choose(page, "cooling-tool")
    elif change == "language":
        page.click('[data-lang="pt"]')
    elif change == "serial":
        page.select_option("#machine", "px210-5200")
    elif change == "machine":
        ask_gated(page, "track-tension", "pd90-7999")
    elif change == "compare":
        page.click("#compare")
    else:
        page.click(".ask")
    assert_waiting(page)
    assert not declared(sent)
    # Coming back does not bring the old declaration with it.
    if change in ("question", "serial", "machine"):
        ask_gated(page, "slow-swing", "px210-4200")
        assert_waiting(page)
        assert not declared(sent)
    page.close()


@pytest.mark.parametrize("lang", ["", "?lang=pt"])
@pytest.mark.parametrize(
    ("question_id", "version"),
    [("slow-swing", "px210-4200"), ("cooling-tool", "px210-5200"), ("track-tension", "pd90-7999")],
)
def test_a_comparison_needs_the_declaration(
    browser: Any, url: str, question_id: str, version: str, lang: str
) -> None:
    page, sent = open_page(browser, url + lang, (360, 800))
    ask_gated(page, question_id, version)
    confirm(page)
    sent.clear()
    page.click("#compare")
    assert_waiting(page)
    context = page.inner_text("#lockout-context")
    for serial in (("7999", "8210") if question_id == "track-tension" else ("4200", "5200")):
        assert serial in context
    assert page.input_value("#question") in context
    assert not declared(sent)
    fits_width(page, 360)
    confirm(page)
    sync_api.expect(page.locator("#result .pair article .path ol")).to_have_count(2)
    asked = declared(sent)
    assert all(request["lockout_confirmed"] is True for request in asked)
    assert len({request["machine"]["serial"] for request in asked}) == 2
    if question_id == "track-tension":
        shown = page.inner_text("#result").replace("\u00a0", " ")
        assert "2800 kPa" in shown and "3100 kPa" in shown
    fits_width(page, 360)
    page.close()


@pytest.mark.parametrize("compare", [False, True], ids=["answer", "compare"])
@pytest.mark.parametrize("lang", ["", "?lang=pt"])
@pytest.mark.parametrize(("question_id", "version"), GATED)
def test_a_recorded_answer_needs_the_declaration(
    browser: Any, url: str, question_id: str, version: str, lang: str, compare: bool
) -> None:
    page, _ = open_page(browser, url + lang, (360, 800))
    page.route("**/v1/ask", lambda route: route.fulfill(status=503, body=""))
    ask_gated(page, question_id, version)
    if compare:
        assert_waiting(page)
        page.click("#compare")
    assert_waiting(page)
    fits_width(page, 360)
    confirm(page)
    sync_api.expect(page.locator("#result .alert").first).to_be_visible()
    sync_api.expect(page.locator("#result .recording")).to_have_count(2 if compare else 1)
    if compare:
        sync_api.expect(page.locator("#result .pair article .path ol")).to_have_count(2)
    else:
        assert page.text_content(".tag.mode") == ("Gravado" if lang else "Recorded")
    assert ANSWER_DATA.search(page.inner_text("#result").replace("\u00a0", " "))
    fits_width(page, 360)
    page.close()


@pytest.mark.parametrize("size", VIEWPORTS)
@pytest.mark.parametrize("lang", ["", "?lang=pt"])
def test_the_declaration_works_from_the_keyboard(
    browser: Any, url: str, lang: str, size: tuple[int, int]
) -> None:
    page, _ = open_page(browser, url + lang, size)
    ask_gated(page, "slow-swing", "px210-5200")
    assert_waiting(page)
    page.locator("#machine").focus()
    for _ in range(200):
        page.keyboard.press("Tab")
        if page.evaluate("document.activeElement.id") == "lockout-confirmed":
            break
    assert page.evaluate("document.activeElement.id") == "lockout-confirmed"
    ringed = """() => {
        const style = getComputedStyle(document.activeElement)
        return style.outlineStyle !== 'none' || style.boxShadow !== 'none'
    }"""
    assert page.evaluate(ringed)
    page.keyboard.press("Space")
    sync_api.expect(page.locator("#lockout-confirmed")).to_be_checked()
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.id") == "show-answer"
    assert page.evaluate(ringed)
    page.keyboard.press("Enter")
    page.wait_for_selector("#result .path ol .node")
    settled(page)
    assert page.evaluate("document.activeElement !== document.body")
    fits_width(page, size[0])
    page.close()


@pytest.mark.parametrize(("question_id", "version"), GATED)
def test_the_declaration_is_not_kept(
    browser: Any, url: str, question_id: str, version: str
) -> None:
    page, sent = open_page(browser, url)
    ask_gated(page, question_id, version)
    confirm(page)
    kept = page.evaluate(
        "JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage),"
        " document.cookie, location.href])"
    )
    assert not re.search("lockout|confirm|declar", kept, re.IGNORECASE), kept
    assert not page.context.cookies()
    sent.clear()
    page.reload()
    page.wait_for_selector("#result article")
    ask_gated(page, question_id, version)
    assert_waiting(page)
    assert not declared(sent)
    page.close()


@pytest.mark.parametrize("answered", [False, True], ids=["ticked", "answered"])
def test_editing_text_revokes_the_declaration(browser: Any, url: str, answered: bool) -> None:
    page, sent = open_page(browser, url)
    ask_gated(page, "slow-swing", "px210-4200")
    if answered:
        confirm(page)
    else:
        assert_waiting(page)
        page.check("#lockout-confirmed")
    sent.clear()
    original = page.input_value("#question")
    page.fill("#question", "Another question")
    assert_no_data(page)
    assert not page.locator("#lockout-confirmed").count()
    page.fill("#question", original)
    page.click(".ask")
    assert_waiting(page)
    assert not declared(sent)
    page.close()


def test_a_late_answer_cannot_restore_an_edited_declaration(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url)
    ask_gated(page, "slow-swing", "px210-4200")
    assert_waiting(page)
    page.check("#lockout-confirmed")
    page.evaluate("""() => {
        const fetchNow = window.fetch
        window.fetch = async (url, options) => {
            const response = await fetchNow(url, {...options, signal: undefined})
            if (url === 'v1/ask') await new Promise(resolve => { window.release = resolve })
            return response
        }
    }""")
    page.click("#show-answer")
    page.wait_for_function("() => !!window.release")
    page.fill("#question", "Changed while waiting")
    page.evaluate("() => window.release()")
    settled(page)
    assert_no_data(page)
    assert not page.locator("#lockout-confirmed").count()
    page.close()


def test_an_older_api_cannot_skip_the_declaration(browser: Any, url: str) -> None:
    page, sent = open_page(browser, url)
    page.route(
        "**/v1/ask",
        lambda route: route.fulfill(
            json={"status": "answered", "text": "2800 kPa", "citations": []}
        ),
    )
    choose(page, "slow-swing")
    settled(page)
    assert_no_data(page)
    assert "No value is shown" in page.inner_text("#result")
    assert not declared(sent)
    page.close()


def test_a_timeout_uses_the_recorded_declaration(browser: Any, url: str) -> None:
    page, _ = open_page(browser, url)
    page.evaluate("""() => {
        AbortSignal.timeout = () => AbortSignal.abort(new DOMException('', 'TimeoutError'))
    }""")
    choose(page, "slow-swing")
    assert_waiting(page)
    confirm(page)
    assert page.text_content(".tag.mode") == "Recorded"
    page.close()


def test_changing_serial_and_language_keeps_keyboard_focus(browser: Any, url: str) -> None:
    page, sent = open_page(browser, url)
    ask_gated(page, "slow-swing", "px210-4200")
    assert_waiting(page)
    sync_api.expect(page.locator("#lockout-confirmed")).to_be_focused()
    page.locator("#machine").focus()
    page.keyboard.press("ArrowDown")
    sync_api.expect(page.locator("#machine")).to_have_value("px210-5200")
    assert_waiting(page)
    sync_api.expect(page.locator("#machine")).to_be_focused(timeout=1500)
    sync_api.expect(page.locator("#status")).to_contain_text("Confirm lockout")
    language = page.locator('[data-lang="pt"]')
    language.focus()
    page.keyboard.press("Enter")
    assert_waiting(page)
    sync_api.expect(language).to_be_focused()
    sync_api.expect(page.locator("#status")).to_contain_text("Confirme o bloqueio")
    assert not declared(sent)
    page.close()


@pytest.mark.parametrize(("width", "height"), ((1366, 768), (1920, 1080), (390, 844)))
def test_only_one_home_animation_at_a_time(browser: Any, url: str, width: int, height: int) -> None:
    mobile = width < 820
    page = browser.new_page(
        viewport={"width": width, "height": height},
        reduced_motion="no-preference",
        is_mobile=mobile,
        has_touch=mobile,
    )
    try:
        page.add_init_script("""
            window.overlaps = []
            requestAnimationFrame(function sample() {
              const video = document.querySelector('#film-video')
              const scene = document.querySelector('#intro-play')
              if (video && !video.paused && scene?.ariaPressed === 'true')
                window.overlaps.push(video.currentTime)
              requestAnimationFrame(sample)
            })
        """)
        page.goto(url + "?lang=en")
        page.wait_for_function("document.querySelector('video').currentTime > 0")
        # Bring the lazy 3D controls into view alongside the film, even on short screens.
        top = page.locator("#intro-stage").evaluate(
            "el => Math.max(0, el.getBoundingClientRect().top + scrollY + 100 - innerHeight)"
        )
        page.evaluate("y => scrollTo(0, y)", top)
        page.wait_for_selector("#intro[data-ready=true][data-mode=webgl]")
        play = page.locator("#intro-play")
        stage = page.locator("#intro-stage-toggle")
        video = page.locator("video")
        film = page.locator("#film-toggle")

        def playback(film_playing: bool, scene_playing: bool) -> None:
            page.wait_for_function(
                """([film, scene]) => !document.querySelector('video').paused === film
                   && document.querySelector('#intro-play').ariaPressed === String(scene)""",
                arg=[film_playing, scene_playing],
            )
            assert page.evaluate("window.overlaps") == []

        playback(True, False)
        sync_api.expect(video).to_be_in_viewport()
        sync_api.expect(stage).to_be_in_viewport(ratio=1)
        assert play.inner_text() == "Play"
        start = video.evaluate("v => v.currentTime")
        page.wait_for_function("t => document.querySelector('video').currentTime > t + 2", arg=start)
        assert page.locator("#intro").get_attribute("data-scene") == "1"
        assert not page.locator("#intro-sheet").is_visible()
        page.locator("#intro").evaluate("el => el.scrollIntoView()")
        playback(False, True)
        # The first timed cue actually advances after the film leaves the viewport.
        page.wait_for_selector("#intro-sheet", state="visible")
        page.evaluate("y => scrollTo(0, y)", top)
        playback(True, False)

        # Activate controls without scrolling them into view and accidentally pausing the film.
        film.evaluate("button => button.click()")
        playback(False, True)
        page.locator("#intro").evaluate("el => el.scrollIntoView()")
        page.evaluate("y => scrollTo(0, y)", top)
        sync_api.expect(video).to_be_in_viewport()
        playback(False, True)
        film.evaluate("button => button.click()")
        playback(True, False)
        if mobile:
            stage.tap()
        else:
            stage.click()
        playback(False, True)
        film.evaluate("button => button.click()")
        playback(True, False)
        page.locator("[data-jump='3']").evaluate("button => button.click()")
        playback(False, True)
        assert page.locator("#intro").get_attribute("data-scene") == "3"

        play.evaluate("button => button.click()")
        playback(False, False)
        film.evaluate("button => button.click()")
        playback(True, False)
        page.locator("#intro").evaluate("el => el.scrollIntoView()")
        playback(False, False)
        page.evaluate("y => scrollTo(0, y)", top)
        playback(True, False)
        page.locator("#intro-stage").evaluate("el => el.click()")
        playback(False, True)
        page.locator("#film-sound").click()
        playback(True, False)
        assert not video.evaluate("v => v.muted")
        video.evaluate("v => { v.currentTime = v.duration - 0.3 }")
        page.wait_for_function("document.querySelector('video').ended")
        playback(False, True)
    finally:
        page.close()
