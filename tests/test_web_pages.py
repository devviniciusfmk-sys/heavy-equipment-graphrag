import re

import pytest
from fastapi.testclient import TestClient
from webdemo.server import ROOT, create_demo_app

PAGES = ("evaluation.html", "how.html")


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_demo_app())


@pytest.mark.parametrize("name", PAGES)
def test_page_and_every_local_file_it_points_to_are_served(client: TestClient, name: str) -> None:
    page = client.get(f"/{name}")
    assert page.status_code == 200
    local = [link for link in re.findall(r'(?:href|src)="([^"#]+)', page.text) if ":" not in link]
    assert local
    for target in local:
        assert client.get(f"/{target}").status_code == 200, target


@pytest.mark.parametrize("name", PAGES)
def test_page_links_to_the_author_and_the_code_at_both_ends(client: TestClient, name: str) -> None:
    page = client.get(f"/{name}").text
    header = page.split("<header>")[1].split("</header>")[0]
    footer = page.split("<footer")[1].split("</footer>")[0]
    for part in (header, footer):
        assert 'href="https://ambern.dev"' in part
        assert 'href="https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag"' in part


@pytest.mark.parametrize("name", PAGES)
def test_pages_link_to_each_other_and_say_the_data_is_fictional(name: str) -> None:
    page = (ROOT / "web" / name).read_text("utf-8")
    nav = page.split('<nav class="index"')[1].split("</nav>")[0]
    assert re.findall(r'data-page="([^"]+)"', nav) == ["./", *PAGES, "real-sources.html"]
    assert re.findall(r'href="([^"]+)" data-page="[^"]+" aria-current="page"', nav) == [name]
    assert "fictional" in page and re.search("fictíci[oa]s", page)


@pytest.mark.parametrize("name", ("index.html", *PAGES))
def test_real_sources_menu_link(client: TestClient, name: str) -> None:
    page = (ROOT / "web" / name).read_text("utf-8")
    nav = page.split('<nav class="index"')[1].split("</nav>")[0]
    assert (
        '<a href="real-sources.html" data-page="real-sources.html" '
        'data-pt="Fontes reais">Real sources</a>'
    ) in nav
    assert client.get("/real-sources.html").status_code == 200


def test_real_sources_link_by_the_question() -> None:
    page = (ROOT / "web" / "index.html").read_text("utf-8")
    top = page.split('id="question"')[1].split('<div class="worksheet">')[0]
    assert (
        '<a href="real-sources.html" data-page="real-sources.html" '
        'data-pt="Pergunte às fontes reais">Ask the real sources</a>'
    ) in top


def test_question_hint_describes_the_preset_questions_in_both_languages() -> None:
    page = (ROOT / "web" / "index.html").read_text("utf-8")
    assert (
        '<span id="hint" data-pt="Respostas em inglês. Aqui, só perguntas prontas.">'
        'Answers are in English. Preset questions only here.</span>'
    ) in page


def test_pages_do_not_describe_free_questions_as_under_test() -> None:
    for path in (ROOT / "web").rglob("*"):
        if path.suffix not in {".html", ".js", ".json"} or "vendor" in path.parts:
            continue
        text = " ".join(path.read_text("utf-8").lower().split())
        assert "em teste" not in text, path
        assert "still being tested" not in text, path


def test_no_score_is_typed_into_the_page() -> None:
    page = (ROOT / "web" / "evaluation.html").read_text("utf-8")
    script = (ROOT / "web" / "evaluation.js").read_text("utf-8")
    for text in (page, script):
        assert not re.search(r"\b\d+/\d+\b|\b[01]\.\d{3}\b|\b[0-9a-f]{40}\b", text)


@pytest.mark.parametrize("name", PAGES)
def test_code_links_point_to_files_in_the_repository(name: str) -> None:
    page = (ROOT / "web" / name).read_text("utf-8")
    paths = re.findall(r"heavy-equipment-graphrag/blob/main/([^\"#]+)", page)
    if name == "how.html":
        assert paths == ["docs/SAFETY.md"]
        assert page.count("blob/main/") == 1
        assert 'href="https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag/blob/main/docs/SAFETY.md"' in page
        assert "newer version" not in page and "versão mais nova" not in page
        assert "confirm the lockout first" in page and "confirme o bloqueio" in page
        return
    assert paths
    for path in paths:
        assert (ROOT / path).is_file(), path


@pytest.mark.parametrize("name", PAGES)
def test_the_content_is_a_single_main_right_after_the_header(name: str) -> None:
    page = (ROOT / "web" / name).read_text("utf-8")
    assert page.count("<main") == page.count("</main>") == 1
    assert page.split("</header>")[1].split("<main")[0].strip() == ""


@pytest.mark.parametrize("name", PAGES)
def test_the_accessible_name_of_the_nav_follows_the_language(name: str) -> None:
    script = (ROOT / "web" / name.replace(".html", ".js")).read_text("utf-8")
    assert "setAttribute('aria-label', t('Pages', 'Páginas'))" in script
