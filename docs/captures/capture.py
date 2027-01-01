"""Record the README captures from a local copy of the site.

The pages are served from disk on a loopback port. Any request to another host is
blocked, so no visit reaches the live site. The real sources page is captured in its
first state and no question is sent.

Needs Playwright with Chromium and ffmpeg. Example:

    python docs/captures/capture.py web docs/captures
"""

import argparse
import functools
import hashlib
import http.server
import json
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Page, sync_playwright

LANGS = ("en", "pt")
SHOTS = ((1440, 900, 1, "desktop"), (390, 844, 2, "mobile"))
GIF_VIEWPORT = (1280, 720)
LIMIT = 5_000_000
HOLD = (
    "document.fonts.ready.then(() => new Promise("
    "r => requestAnimationFrame(() => requestAnimationFrame(r))))"
)


class Handler(http.server.SimpleHTTPRequestHandler):
    """Serve a folder under a URL prefix, quietly."""

    mount = "/graphrag/"

    def log_message(self, format: str, *args: object) -> None:
        pass

    def translate_path(self, path: str) -> str:
        path = urlsplit(path).path
        if path.startswith(self.mount):
            path = "/" + path[len(self.mount) :]
        return super().translate_path(path)


def serve(root: Path, mount: str) -> tuple[http.server.ThreadingHTTPServer, str]:
    handler = type("Mounted", (Handler,), {"mount": mount})
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(handler, directory=str(root))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}{mount}"


def git_state(folder: Path) -> tuple[str, bool]:
    def run(*args: str) -> str:
        return subprocess.check_output(
            ["git", "-C", str(folder), *args], text=True, stderr=subprocess.DEVNULL
        ).strip()

    try:
        return run("rev-parse", "HEAD"), bool(run("status", "--porcelain", "--", "."))
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "not a git folder", True


def open_page(
    browser, blocked: list[str], url: str, width: int, height: int, scale: int, script: str = ""
) -> Page:
    context = browser.new_context(
        viewport={"width": width, "height": height}, device_scale_factor=scale
    )
    if script:
        context.add_init_script(script)
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.errors = errors

    def gate(route) -> None:
        if urlsplit(route.request.url).hostname == "127.0.0.1":
            route.continue_()
        else:
            blocked.append(route.request.url)
            route.abort()

    page.route("**/*", gate)
    page.goto(url)
    return page


# The page plays from requestAnimationFrame and performance.now. The recording replaces both
# with a clock that only moves when the script moves it, so every frame is the page's own
# drawing at an exact moment, whatever the speed of the machine.
CLOCK = """
(() => {
  const queue = []
  window.__t = 1000
  window.__manual = false
  performance.now = () => window.__t
  const raf = window.requestAnimationFrame.bind(window)
  window.__paint = () => new Promise(done => raf(() => raf(done)))
  window.requestAnimationFrame = callback => {
    if (!window.__manual) return raf(() => callback(window.__t))
    queue.push(callback)
    return queue.length
  }
  window.__advance = milliseconds => {
    window.__manual = true
    window.__t += milliseconds
    for (const callback of queue.splice(0)) callback(window.__t)
  }
})()
"""


def wait_presentation(page: Page) -> None:
    # The presentation loads only when it comes into view, below the film.
    page.evaluate("document.querySelector('#intro').scrollIntoView()")
    page.wait_for_selector('#intro[data-ready="true"]', timeout=150_000)
    mode = page.evaluate("document.querySelector('#intro').dataset.mode")
    if mode != "webgl":
        raise SystemExit(f"the presentation is in '{mode}' mode, not WebGL")
    page.evaluate(HOLD)


def show(page: Page, scene: int) -> None:
    """Pause on the end of a scene, using the step bar, then wait for two painted frames."""
    page.click(f'#intro-steps [data-jump="{scene}"]')
    page.evaluate("window.scrollTo(0, 0)")
    page.evaluate(HOLD)


def shots(browser, base: str, home: str, out: Path, blocked: list[str], real: bool) -> list[dict]:
    rows = []
    for lang in LANGS:
        for width, height, scale, kind in SHOTS:
            page = open_page(browser, blocked, f"{base}{home}?lang={lang}", width, height, scale)
            wait_presentation(page)
            show(page, 5)
            name = f"home-{kind}-{lang}.png"
            page.screenshot(path=out / name)
            rows.append({"file": name, "page": home, "lang": lang, "width": width})
            page.context.close()
            if not real:
                continue

            page = open_page(
                browser, blocked, f"{base}real-sources.html?lang={lang}", width, height, scale
            )
            page.wait_for_selector("#source-form")
            page.evaluate(HOLD)
            name = f"real-sources-{kind}-{lang}.png"
            page.screenshot(path=out / name)
            overflow = page.evaluate(
                "document.documentElement.scrollWidth - document.documentElement.clientWidth"
            )
            rows.append(
                {
                    "file": name,
                    "page": "real-sources.html",
                    "lang": lang,
                    "width": width,
                    "horizontal_overflow": overflow,
                }
            )
            page.context.close()
    return rows


def record(
    browser,
    base: str,
    home: str,
    lang: str,
    out: Path,
    blocked: list[str],
    fps: int,
    width: int,
    colors: int,
) -> dict:
    page = open_page(browser, blocked, f"{base}{home}?lang={lang}", *GIF_VIEWPORT, 1, script=CLOCK)
    wait_presentation(page)
    # Let the frame already requested in real time finish, then hand the clock to the script.
    page.evaluate("window.__manual = true")
    page.evaluate("window.__paint()")
    work = Path(tempfile.mkdtemp(prefix="gif-"))
    try:
        count = 0
        step = 1000 / fps
        playing = "document.querySelector('#intro-play').getAttribute('aria-pressed') === 'true'"
        # The first frame is the start of the first scene, then one frame per tick until the
        # presentation stops by itself on its last scene.
        while True:
            page.evaluate(f"window.__advance({0 if count == 0 else step})")
            page.screenshot(path=work / f"{count:04d}.png")
            count += 1
            if not page.evaluate(playing):
                break
            if count > 90 * fps:
                raise SystemExit("the presentation did not stop after 90 seconds")
        seconds = round((count - 1) / fps)
        page.context.close()
        palette = work / "palette.png"
        scale = f"scale={width}:-1:flags=lanczos"
        frames = ["-framerate", str(fps), "-i", str(work / "%04d.png")]
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                *frames,
                "-vf",
                f"{scale},palettegen=max_colors={colors}:stats_mode=diff",
                str(palette),
            ],
            check=True,
        )
        name = f"home-3d-{lang}.gif"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                *frames,
                "-i",
                str(palette),
                "-lavfi",
                f"{scale} [x]; [x][1:v] paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle",
                "-loop",
                "0",
                str(out / name),
            ],
            check=True,
        )
    finally:
        shutil.rmtree(work)
    size = (out / name).stat().st_size
    if size >= LIMIT:
        raise SystemExit(f"{name} has {size} bytes, over the {LIMIT} byte limit")
    return {"file": name, "frames": count, "fps": fps, "seconds": seconds, "bytes": size}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("web", type=Path, help="folder with the site pages")
    parser.add_argument("out", type=Path, help="folder for the PNG and GIF files")
    parser.add_argument("--home", default="index.html", help="presentation page, from the mount")
    parser.add_argument("--mount", default="/graphrag/", help="URL prefix used by the live site")
    parser.add_argument("--fps", type=int, default=5)
    parser.add_argument("--width", type=int, default=800, help="GIF width in pixels")
    parser.add_argument("--colors", type=int, default=128)
    parser.add_argument("--only", choices=("shots", "gif"), help="skip the other output")
    parser.add_argument("--lang", choices=LANGS, help="record the GIF for one language only")
    parser.add_argument("--no-real", action="store_true", help="skip the real sources page")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    sha, dirty = git_state(args.web)
    # ANGLE needs no display for software WebGL, and a stale DISPLAY makes it fail.
    os.environ.pop("DISPLAY", None)
    server, base = serve(args.web, args.mount)
    blocked: list[str] = []
    report: dict = {"commit": sha, "uncommitted_changes": dirty, "shots": [], "gifs": []}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
            )
            report["browser"] = browser.version
            if args.only != "gif":
                report["shots"] = shots(
                    browser, base, args.home, args.out, blocked, not args.no_real
                )
            if args.only != "shots":
                for lang in (args.lang,) if args.lang else LANGS:
                    report["gifs"].append(
                        record(
                            browser,
                            base,
                            args.home,
                            lang,
                            args.out,
                            blocked,
                            args.fps,
                            args.width,
                            args.colors,
                        )
                    )
            browser.close()
    finally:
        server.shutdown()
    report["blocked_external_requests"] = sorted(set(blocked))
    for row in report["shots"] + report["gifs"]:
        row["sha256"] = digest(args.out / row["file"])
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
