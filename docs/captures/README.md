# Captures

[The terminal capture](make-demo.png) shows the actual output of `make demo` at commit `a81b7fb`. Docker log lines are omitted so the two PX-210 answers, their quotations and their graph paths are easy to read.

[The 3D machine page](machine-3d.png) shows the version live at [ambern.dev/graphrag](https://ambern.dev/graphrag/machine3d/) on 30 December 2026.

## Home page and real sources

These files come from a local copy of the site, not from ambern.dev. They were captured on 31 December 2026 from the `web` folder at commit `cfee117`, served from disk on a loopback port. The script blocked every request to another host, so the capture sent no visit to the live site.

| File | What it shows |
|---|---|
| [home-3d-en.gif](home-3d-en.gif), [home-3d-pt.gif](home-3d-pt.gif) | The whole home page presentation, 38 seconds in seven scenes, 1280 × 720 pixels shown at 800 pixels wide, 5 frames per second. |
| `home-desktop-en.png`, `home-desktop-pt.png` | The home page on a 1440 × 900 screen, at scene 5. |
| `home-mobile-en.png`, `home-mobile-pt.png` | The home page on a 390 × 844 screen at twice the pixel density, at scene 5. |
| `real-sources-desktop-en.png`, `real-sources-desktop-pt.png` | The real sources page on a 1440 × 900 screen, before any question. |
| `real-sources-mobile-en.png`, `real-sources-mobile-pt.png` | The real sources page on a 390 × 844 screen at twice the pixel density, before any question. |

The presentation frames come from the page's own scene function, so each frame is an exact moment of the real page and not a screen recording. No question was sent on the real sources page.

To record again, install Playwright with Chromium and ffmpeg, then run `python docs/captures/capture.py web docs/captures` from the repository root. The script prints the commit, the browser version and a SHA-256 for each file.

## Film

[film-en.gif](film-en.gif) is a short silent clip of the 1:42 film that opens the home page. The film uses a fictional machine and data, and its narration is AI-generated. The full film is in the `web` folder in two sizes, 720p and 480p, and a phone loads only the smaller one.

[Recording guide](../DEMO.md)
