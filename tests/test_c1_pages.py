"""C1: Evaluation uses measured results, and How it works matches the demo."""

import json
import re
import threading
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from evals.report import macro_recall, stage_grade
from evals.results import MODES, Run
from webdemo.evaluation import build

from tests.test_web_evaluation import example_run

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
FAIR_EN = "In this evaluation, text mode quotes the first passage it finds. In the API it never states a value."
FAIR_PT = "Nesta avaliação, o modo texto cita o primeiro trecho que encontra. Na API, ele nunca informa um valor."
NEWER_EN = "This demo runs a newer version than the code published on GitHub."
NEWER_PT = "Esta demonstração roda uma versão mais nova que o código publicado no GitHub."
SCORE = re.compile(r"\b\d+/\d+\b|\b[01]\.\d{3}\b|\b[0-9a-f]{40}\b")


def _page(name: str) -> str:
    return (WEB / name).read_text("utf-8")


def test_scores_are_read_from_the_file_not_typed_in() -> None:
    for name in ("evaluation.html", "evaluation.js"):
        assert not SCORE.search(_page(name))
    data = json.loads((WEB / "data" / "evaluation.json").read_text("utf-8"))
    run = Run.model_validate_json((ROOT / "evals/results/round-3.json").read_bytes())
    assert run.round == 3 and run.split == "all" and run.text_policy == "first_section"
    assert data["commit"] == run.commit
    assert data["splits"]["test"]["hybrid"] == build()["splits"]["test"]["hybrid"]
    for split in ("test", "dev"):
        for mode in MODES:
            rows = [o for o in run.observations if (o.grade.split, o.grade.mode) == (split, mode)]
            for stage in ("first", "confirmed"):
                grades = [stage_grade(o, stage) for o in rows]
                recall = macro_recall(grades)
                assert recall is not None
                assert data["splits"][split][mode][stage]["recall"] == f"{float(recall):.3f}"


def test_how_it_works_drops_main_file_links_and_states_the_limits() -> None:
    page = _page("how.html")
    assert page.count("blob/main/") == 1
    assert 'href="https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag/blob/main/docs/SAFETY.md"' in page
    assert NEWER_EN not in page and NEWER_PT not in page
    check = page.split("Check the request", 1)[1].split("</li>", 1)[0]
    assert "locked out and depressurised" in check and "bloqueada e despressurizada" in check
    limits = page.split('id="limits"', 1)[1]
    assert ("If a question has a word the engine does not know, it asks you to confirm the "
            "lockout first. After that it trusts you and can miss a danger warning phrased "
            "another way.") in limits
    assert "pode deixar passar um aviso de perigo escrito de outra forma" in limits
    assert "344 of 825 new dangerous questions (42%)" in limits
    assert "344 de 825 perguntas perigosas novas (42%)" in limits
    assert "blob/main/docs/SAFETY.md" in limits
    assert "The manuals in this demo are synthetic" in page
    assert "caso real de fonte pública em Fontes reais" in page
    assert 'data-page="real-sources.html"' in limits and "Real sources page" in limits
    assert "home page cites" not in page and "a página inicial cita" not in page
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
    assert "Text mode never states a value by design" not in script
    assert "O modo texto nunca informa um valor" not in script
    page = _page("evaluation.html")
    assert "This demo uses the same engine" in page and "O motor é o mesmo" in page
    assert "Response time was not measured" not in page and "tempo de resposta" not in page
    assert "not to this demo" not in page and "não do código atual" not in page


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
@pytest.mark.parametrize(("path", "example"), [
    ("evaluation.html", False), ("how.html", False), ("evaluation.html", True),
])
def test_pages_do_not_spill_sideways(
    site_url: str, width: int, lang: str, path: str, example: bool, tmp_path: Path,
) -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = _chrome()
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=chrome, args=["--no-sandbox"]
        ) if chrome else playwright.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": 900})
        if example:
            source = tmp_path / "example.json"
            source.write_text(example_run().model_dump_json(), encoding="utf-8")
            data = build(source)
            page.route("**/data/evaluation.json", lambda route: route.fulfill(json=data))
        else:
            data = json.loads((WEB / "data" / "evaluation.json").read_text("utf-8"))
        page.goto(site_url + path + lang)
        page.wait_for_timeout(300)
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        if path == "evaluation.html":
            def local(value: str) -> str:
                return value.replace(".", ",") if lang else value

            assert data["source"] == "evals/results/round-3.json"
            hybrid = data["splits"]["test"]["hybrid"]
            assert page.locator("#overview dd").all_inner_texts() == [
                hybrid["first"]["correct"], hybrid["confirmed"]["correct"],
                hybrid["confirmed"]["wrong_value"],
            ]
            assert page.locator("#overview #known-cases").is_visible()
            recall = page.locator(".recall-first")
            assert recall.count() == 1
            shown = recall.inner_text()
            labels = ("Primeira resposta", "Depois de confirmar") if lang else (
                "First answer", "After confirmation",
            )
            assert all(label in shown for label in labels)
            stages = ("first", "confirmed")
            expected = [local(data["splits"]["test"][mode][stage]["recall"])
                        for mode in ("text", "hybrid") for stage in stages]
            assert recall.locator("td").all_inner_texts() == expected
            assert all(value in shown for value in expected)
            for split in ("test", "dev"):
                table = page.locator(f'table[data-split="{split}"]')
                for key in ("correct", "recall", "wrong_value", "correct_refusals", "undue_refusals"):
                    for stage in stages:
                        row_cells = table.locator(f'tr.{key}[data-stage="{stage}"] td')
                        assert row_cells.all_inner_texts() == [
                            local(data["splits"][split][mode][stage][key]) for mode in MODES
                        ]
            cases = page.inner_text("#known-cases")
            assert str(data["test_count"]) in cases
            assert ("não foi cego" if lang else "not a blind test") in cases
            assert page.inner_text("#confirmations").endswith(f": {data['hybrid_confirmations']}.")
            assert page.locator("#scores li code").all_inner_texts() == [
                error["id"] for error in data["errors"]
            ]
            assert "Hybrid errors" not in shown and "Erros do híbrido" not in shown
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
        else:
            diagram = page.locator(".architecture svg")
            assert diagram.is_visible()
            assert diagram.locator("text:nth-child(odd)").all_text_contents() == (
                ["Documentos", "Carga", "PostgreSQL e grafo", "Busca", "Verificação", "Resposta"]
                if lang else
                ["Documents", "Ingestion", "PostgreSQL and graph", "Search", "Verification", "Answer"]
            )
            assert diagram.evaluate("svg => svg.getBBox().x + svg.getBBox().width <= svg.viewBox.baseVal.width")
            assert page.locator('#limits [data-page]').get_attribute("href") == "real-sources.html" + lang
        browser.close()
