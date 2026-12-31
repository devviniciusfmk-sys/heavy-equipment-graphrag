"""The safety refusal must not point to a machine part."""

from typing import Any

import pytest

from tests.test_home_intro_browser import (
    NO_WEBGL,
    close_browser,
    open_browser,
    ready,
    sheet,
    visit,
)


@pytest.fixture(scope="module")
def sync_api() -> Any:
    return pytest.importorskip("playwright.sync_api")


@pytest.mark.parametrize("mode", ["webgl", "reduce", "no-webgl"])
def test_safety_scene_keeps_amber_on_the_lock_only(sync_api: Any, mode: str) -> None:
    motion = "reduce" if mode == "reduce" else "no-preference"
    playwright, page = open_browser(sync_api, 360, 800, reduced_motion=motion)
    try:
        if mode == "no-webgl":
            page.context.add_init_script(NO_WEBGL)
        visit(page, "/", "pt")
        ready(page)
        assert page.locator("#intro").get_attribute("data-mode") == (
            "webgl" if mode == "webgl" else "still"
        )
        sheet(page, 5)
        sheet(page, 6)
        if mode != "webgl":
            page.wait_for_function("""() => {
                const img = document.querySelector('#intro-stage img')
                return !img.hidden && img.src.endsWith('/6.webp') && img.naturalWidth > 0
            }""")
        samples = page.evaluate(
            """async (live) => {
            const stage = document.querySelector('#intro-stage')
            const source = stage.querySelector(live ? 'canvas' : 'img')
            const draw = live ? (await import('./intro/scene.js')).draw : null
            if (!live) await source.decode()
            const canvas = document.createElement('canvas')
            const ctx = canvas.getContext('2d', {willReadFrequently: true})
            return (live ? [0, .24, .45, .51, .85, 1] : [1]).map(t => {
                if (live) draw(6, t, 'pt')
                const w = canvas.width = source.naturalWidth || source.width
                const h = canvas.height = source.naturalHeight || source.height
                ctx.drawImage(source, 0, 0)
                const pixels = ctx.getImageData(0, 0, w, h).data
                let lock = 0, outside = 0
                for (let i = 0; i < pixels.length; i += 4) {
                    const r = pixels[i], g = pixels[i + 1], b = pixels[i + 2]
                    if (pixels[i + 3] < 50 || r < 120 || r - b < 65 || g - b < 30) continue
                    // The lock is below the boom. A line or decal adds amber elsewhere.
                    const x = (i / 4 % w) / w, y = Math.floor(i / 4 / w) / h
                    if (x > .5 && x < .8 && y > .45 && y < .78) lock++
                    else outside++
                }
                return {t, lock, outside}
            })
        }""",
            mode == "webgl",
        )
        for sample in samples:
            assert sample["outside"] == 0, sample
            assert sample["lock"] > 80, sample
    finally:
        close_browser(playwright)
