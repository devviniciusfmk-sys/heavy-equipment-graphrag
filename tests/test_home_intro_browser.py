"""Browser checks for the home intro. Collection stays green when Playwright is absent."""

from __future__ import annotations

import glob
import mimetypes
import os
from pathlib import Path
from typing import Any

import pytest

WEB = Path(__file__).resolve().parents[1] / "web"
ORIGIN = "http://home.test"
VIEWPORTS = ((360, 800), (390, 844), (1280, 720), (1440, 900))
PAGES = ("/", "/real-sources.html", "/machine3d/", "/evaluation.html", "/how.html")
TYPES = {
    ".js": "text/javascript",
    ".css": "text/css",
    ".json": "application/json",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".glb": "model/gltf-binary",
}
NO_WEBGL = """
(() => {
  const original = HTMLCanvasElement.prototype.getContext
  HTMLCanvasElement.prototype.getContext = function (kind, ...args) {
    if (String(kind).toLowerCase().includes('webgl')) return null
    return original.call(this, kind, ...args)
  }
})()
"""
SCENES = {
    1: ("210 N·m", "Before you start: lock out the hydraulic circuit."),
    2: ("Worn swing seal",),
    3: ("Before serial 5000 the seal torque is 210 N·m.",),
    4: ("210 N·m",),
    5: ("245 N·m", "SB-12"),
    6: ("I will not help skip a safety step.",),
    7: ("Team training card",),
}


@pytest.fixture(scope="module")
def sync_api() -> Any:
    return pytest.importorskip("playwright.sync_api")


def launch_args() -> dict[str, Any]:
    shells = sorted(
        glob.glob(
            os.path.expanduser(
                "~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell"
            )
        )
    )
    args: dict[str, Any] = {"args": ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]}
    if shells:
        args["executable_path"] = shells[0]
    return args


def serve(route: Any) -> None:
    path = route.request.url.removeprefix(ORIGIN).split("?", 1)[0]
    if path in {"", "/"}:
        path = "/index.html"
    file = WEB / path.lstrip("/")
    if file.is_dir():
        file = file / "index.html"
    if not file.is_file():
        route.fulfill(status=404, body=b"")
        return
    kind = (
        TYPES.get(file.suffix) or mimetypes.guess_type(file.name)[0] or "application/octet-stream"
    )
    route.fulfill(body=file.read_bytes(), content_type=kind)


def open_browser(sync_api: Any, width: int, height: int, **options: Any) -> tuple[Any, Any]:
    playwright = sync_api.sync_playwright().start()
    browser = playwright.chromium.launch(**launch_args())
    context = browser.new_context(viewport={"width": width, "height": height}, **options)
    page = context.new_page()
    page.route(f"{ORIGIN}/**", serve)
    page.set_default_timeout(20000)
    return playwright, page


def close_browser(playwright: Any) -> None:
    playwright.stop()


def visit(page: Any, path: str) -> None:
    page.goto(f"{ORIGIN}{path}")


def ready(page: Any) -> None:
    # The presentation loads only when it comes into view, below the film.
    page.evaluate("document.querySelector('#intro').scrollIntoView()")
    page.wait_for_selector("#intro[data-ready='true']")


def sheet(page: Any, number: int) -> str:
    page.locator(f"#intro-steps button[data-jump='{number}']").click()
    page.wait_for_function(
        "(expected) => document.querySelector('#intro')?.dataset.scene === expected",
        arg=str(number),
    )
    return str(page.locator("#intro-sheet").inner_text())


@pytest.mark.parametrize(("width", "height"), [(390, 844), (1440, 900)])
def test_ambern_project_menu(sync_api: Any, width: int, height: int) -> None:
    playwright, page = open_browser(sync_api, width, height, reduced_motion="reduce")
    try:
        visit(page, "/")
        button = page.locator("ambern-nav summary")
        assert button.inner_text().strip() == ("Menu" if width == 390 else "Projects")
        button.press("Enter")
        current = page.locator('ambern-nav details[data-current] a[aria-current="page"]')
        sync_api.expect(current).to_be_in_viewport(ratio=1)
        current.focus()
        page.keyboard.press("Escape")
        sync_api.expect(button).to_be_focused()
        assert not current.is_visible()
        button.click()
        sync_api.expect(current).to_be_visible()
        page.mouse.click(4, 70)
        assert not current.is_visible()
    finally:
        close_browser(playwright)


@pytest.mark.parametrize(("width", "height"), VIEWPORTS)
def test_intro_fits_the_viewport(sync_api: Any, width: int, height: int) -> None:
    playwright, page = open_browser(sync_api, width, height, reduced_motion="reduce")
    try:
        visit(page, "/")
        ready(page)
        page.wait_for_function(
            "() => { const img = document.querySelector('#intro-stage img'); return img && !img.hidden }",
        )
        box = page.locator("#intro").bounding_box()
        stage = page.locator("#intro-stage img").bounding_box()
        assert box is not None and stage is not None
        assert stage["y"] < height and stage["height"] > 40
        assert page.evaluate("() => document.documentElement.scrollWidth <= innerWidth + 1")
        if width >= 1280:
            assert box["y"] >= -1 and box["y"] + box["height"] <= height + 1
        if width <= 400:
            question = page.locator("#question").bounding_box()
            assert question is not None and 0 <= question["y"] < height
            # The title sits above this block. Only the scene and the controls stay within 490px.
            span = page.evaluate("""() => {
              const scene = document.querySelector('#intro .intro-scene').getBoundingClientRect()
              const controls = document.querySelector('#intro .intro-controls').getBoundingClientRect()
              return controls.bottom - scene.top
            }""")
            assert span <= 491
        assert page.locator("nav.index a").count() == 6
        assert page.locator("a.talk").count() == 1
        assert page.locator("#intro[data-mode='still']").count() == 1
        assert page.locator("#intro-stage canvas").count() == 0
    finally:
        close_browser(playwright)


@pytest.mark.parametrize(("width", "height"), VIEWPORTS)
def test_film_opens_the_page(sync_api: Any, width: int, height: int) -> None:
    playwright, page = open_browser(sync_api, width, height, reduced_motion="reduce")
    try:
        visit(page, "/")
        video = page.locator("#film-video").bounding_box()
        header = page.locator("header").bounding_box()
        assert video is not None and header is not None and header["y"] >= -1
        assert video["y"] >= 0 and video["y"] + video["height"] <= height
        assert page.evaluate("() => document.documentElement.scrollWidth <= innerWidth + 1")
        # Reduced motion: nothing is downloaded before the reader asks for the film.
        assert page.evaluate("() => document.querySelector('#film-video').currentSrc") == ""
        toggle = page.locator("#film-toggle")
        assert toggle.get_attribute("aria-label") == (
            "Play the film without sound"
        )
        heading = page.locator("h1").bounding_box()
        assert heading and heading["y"] + heading["height"] < video["y"]
        assert page.locator("#intro h2").evaluate(
            "el => parseFloat(getComputedStyle(el).fontSize) < "
            "parseFloat(getComputedStyle(document.querySelector('h1')).fontSize)"
        )
        page.locator("#film-try").press("Enter")
        sync_api.expect(page.locator("#question")).to_be_focused()
        sync_api.expect(page.locator("#question")).to_be_in_viewport()
        button = page.locator("#film-sound")
        assert button.inner_text() == (
            "Watch from the start with sound"
        )
        button.click()
        size = "480p" if width <= 820 else "720p"
        page.wait_for_function(
            "(size) => document.querySelector('#film-video').src.endsWith(`film-en-${size}.mp4`)",
            arg=size,
        )
        assert page.evaluate("() => !document.querySelector('#film-video').muted")
        # The player's own controls take over once the sound is on.
        assert not toggle.is_visible()
    finally:
        close_browser(playwright)


def test_keyboard_focus_and_reduced_motion(sync_api: Any) -> None:
    playwright, page = open_browser(sync_api, 1280, 720, reduced_motion="reduce")
    try:
        visit(page, "/")
        ready(page)
        play = page.locator("#intro-play")
        assert play.is_visible()
        assert play.get_attribute("aria-pressed") is None
        assert play.inner_text() == ("Next")
        assert page.locator("#intro").get_attribute("data-scene") == "1"
        play.focus()
        page.keyboard.press("3")
        assert page.locator("#intro").get_attribute("data-scene") == "3"
        page.keyboard.press("ArrowRight")
        assert page.locator("#intro").get_attribute("data-scene") == "4"
        page.keyboard.press("ArrowLeft")
        assert page.locator("#intro").get_attribute("data-scene") == "3"
        page.keyboard.press("7")
        assert page.locator("#intro").get_attribute("data-scene") == "7"
        page.locator("#intro-ask").click()
        page.wait_for_function("() => document.activeElement?.id === 'question'")
        assert page.evaluate("() => location.hash") == "#query"
    finally:
        close_browser(playwright)


def test_seven_scenes_remain_without_webgl(sync_api: Any) -> None:
    playwright, page = open_browser(sync_api, 390, 844, reduced_motion="no-preference")
    try:
        page.context.add_init_script(NO_WEBGL)
        visit(page, "/")
        ready(page)
        assert page.locator("#intro").get_attribute("data-mode") == "still"
        assert page.evaluate("() => !matchMedia('(prefers-reduced-motion: reduce)').matches")
        assert page.locator("#intro-stage img").is_visible()
        assert page.locator("#intro-stage canvas").count() == 0
        assert page.locator("#intro-steps button[data-jump]").count() == 7
        for number, parts in SCENES.items():
            text = sheet(page, number)
            assert all(part in text for part in parts), (number, text)
            if number == 6:
                assert "N·m" not in text
    finally:
        close_browser(playwright)


def test_webgl_autoplay_shows_pause(sync_api: Any) -> None:
    playwright, page = open_browser(sync_api, 1280, 720, reduced_motion="no-preference")
    try:
        visit(page, "/")
        ready(page)
        intro = page.locator("#intro")
        play = page.locator("#intro-play")
        assert intro.get_attribute("data-mode") == "webgl"
        assert play.is_visible() and play.get_attribute("aria-pressed") == "true"
        assert play.inner_text() == "Pause"
        # The serial number is drawn at the top of the stage, so the button stays at the bottom.
        stage = page.locator("#intro-stage").bounding_box()
        toggle = page.locator("#intro-stage-toggle").bounding_box()
        assert toggle["y"] > stage["y"] + stage["height"] / 2
        play.click()
        assert play.get_attribute("aria-pressed") == "false"
        assert play.inner_text() == "Play"
    finally:
        close_browser(playwright)


@pytest.mark.parametrize(("width", "height"), ((360, 800), (1440, 900)))
def test_menu_contact_and_notices_at_each_width(
    sync_api: Any,
    width: int,
    height: int,
) -> None:
    playwright, page = open_browser(sync_api, width, height, reduced_motion="reduce")
    try:
        for path in PAGES:
            visit(page, path)
            if path == "/":
                ready(page)
            expected = "en"
            assert page.locator("html").get_attribute("lang") == expected
            assert page.locator("nav.index a").count() == 6
            assert page.locator("a.talk").count() == 1
            assert page.evaluate("() => document.documentElement.scrollWidth <= innerWidth + 1")
        visit(page, "/")
        ready(page)
        loose = page.evaluate("""() => [...document.querySelectorAll('a')].filter(anchor => {
          if (anchor.classList.contains('skip') || anchor.classList.contains('talk')) return false
          if (anchor.matches('.film-brand a[href="https://ambern.dev"], #data-access a')) return false
          return !anchor.closest('header, footer, nav.index, #intro, #result')
        }).map(anchor => anchor.textContent.trim())""")
        assert loose == []
        page.wait_for_function(
            """() => /210\\s*N·m/.test(
              (document.querySelector('#result')?.innerText || '').replaceAll('\\u00a0', ' '))""",
        )
        count = page.evaluate("""() => {
          const text = (document.querySelector('#result')?.innerText || '').replaceAll('\\u00a0', ' ')
          return (text.match(/210 N·m/g) || []).length
        }""")
        assert 1 <= count <= 2
        assert "Safety: hydraulic lockout." in page.locator("#result").inner_text()
        visit(page, "/how.html")
        assert page.locator("#limits-title").is_visible()
        visit(page, "/real-sources.html")
        limits = page.locator("body").inner_text()
        assert "40" in limits and "400" in limits
        visit(page, "/evaluation.html")
        page.wait_for_function(
            """() => {
              const text = document.body.innerText
              return text.includes('This was not a blind test.')
            }""",
        )
    finally:
        close_browser(playwright)


@pytest.mark.parametrize(("width", "height"), ((360, 800), (390, 844)))
def test_waiting_scene_has_no_blank_answer_space(
    sync_api: Any, width: int, height: int
) -> None:
    playwright, page = open_browser(sync_api, width, height, reduced_motion="no-preference")
    try:
        visit(page, "/")
        page.wait_for_function("document.querySelector('video').currentTime > 0")
        # Keep a strip of the playing film in view so the first answer is still pending.
        page.locator("video").evaluate("v => scrollBy(0, v.getBoundingClientRect().bottom - 24)")
        page.wait_for_selector("#intro[data-ready=true][data-mode=webgl]")
        assert page.locator("#intro-play").get_attribute("aria-pressed") == "false"
        assert not page.locator("#intro-sheet").is_visible()
        question = page.locator("#intro-question").bounding_box()
        steps = page.locator("#intro-steps").bounding_box()
        assert question and steps
        gap = steps["y"] - question["y"] - question["height"]
        assert 0 <= gap <= 16, (width, gap)
        assert steps["y"] + steps["height"] <= height
    finally:
        close_browser(playwright)


@pytest.mark.parametrize(("width", "height"), ((360, 800), (1440, 900)))
def test_operation_questions_use_the_advertised_serial(
    sync_api: Any, width: int, height: int
) -> None:
    playwright, page = open_browser(sync_api, width, height, reduced_motion="reduce")
    try:
        visit(page, "/")
        page.wait_for_selector("#result[aria-busy=false]")
        assert page.locator("#query + #operation h2").inner_text() == (
            "For your operation"
        )
        assert page.locator("#operation [data-example]").count() == 3
        examples = (
            ("slow-swing", "px210-5200", "PX-7731-C"),
            ("return-filter", "pl150-2600", "850 kPa"),
            ("swing-seal", "px210-4200", "210 N·m"),
        )
        for slug, version, answer in examples:
            button = page.locator(f'#operation [data-example="{slug}"]')
            question = button.locator(".example-question").inner_text()
            assert version.split("-")[-1] in button.locator(".example-serial").inner_text()
            button.press("Enter")
            page.wait_for_selector("#result[aria-busy=false]")
            assert page.locator("#question").input_value() == question
            assert page.locator("#machine").input_value() == version
            if slug == "slow-swing":
                sync_api.expect(page.locator("#lockout-confirmed")).to_be_focused()
                assert page.locator("#show-answer").is_disabled()
                assert answer not in page.locator("#result").inner_text()
                page.locator("#lockout-confirmed").check()
                page.locator("#show-answer").click()
            page.wait_for_selector("#result .source")
            shown = page.locator("#result .answer").inner_text().replace("\xa0", " ")
            assert answer in shown
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    finally:
        close_browser(playwright)
