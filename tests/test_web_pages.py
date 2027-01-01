import re
from urllib.parse import urljoin

import pytest
from fastapi.testclient import TestClient
from webdemo.server import ROOT, create_demo_app

PAGES = ("evaluation.html", "how.html")
SITE = ("index.html", "real-sources.html", "machine3d/index.html", *PAGES)
CODE = "https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag"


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


@pytest.mark.parametrize("name", SITE)
def test_site_menu_and_current_page(client: TestClient, name: str) -> None:
    html = (ROOT / "web" / name).read_text("utf-8")
    assert html.count("<nav ") == 1
    nav = html.split("<header>")[1].split("</header>")[0].split("<nav ")[1].split("</nav>")[0]
    assert 'aria-label="Pages" data-pt-label="Páginas"' in nav
    links = re.findall(r'<a href="([^"]+)"([^>]+)>([^<]+)</a>', nav)
    assert [en for _, _, en in links] == [
        "Demo", "Real sources", "3D machine", "Evaluation", "How it works", "Code",
    ]
    assert re.findall(r'data-pt="([^"]+)"', nav) == [
        "Demo", "Fontes reais", "Máquina 3D", "Avaliação", "Como funciona", "Código",
    ]
    assert links[-1][0] == CODE
    assert nav.count('aria-current="page"') == 1
    for (href, attrs, _), dest in zip(links[:-1], SITE, strict=True):
        assert f'data-page="{href}"' in attrs
        assert ('aria-current="page"' in attrs) == (dest == name)
        target = urljoin("/graphrag/" + name, href)
        assert target == "/graphrag/" + dest.removesuffix("index.html")
        assert client.get(target.removeprefix("/graphrag")).status_code == 200


@pytest.mark.parametrize("name", SITE)
def test_site_contact_and_footer(name: str) -> None:
    page = (ROOT / "web" / name).read_text("utf-8")
    assert page.count('class="talk"') == 1
    assert 'data-pt="Falar com a Ambern">Talk to Ambern</a>' in page
    assert "one manual you can share and ten questions from your team" in page
    assert "um manual que você possa compartilhar e dez perguntas da sua equipe" in page
    assert 'data-pt-href="mailto:vinicius@ambern.dev?' in page
    footer = page.split("<footer")[1].split("</footer>")[0]
    assert 'href="https://ambern.dev"' in footer
    assert f'href="{CODE}"' in footer
    assert "Do not use on real equipment" in footer
    assert "Não usar em máquinas reais" in footer
    assert "fictional" in page and re.search("fictíci[oa]s", page)


def test_the_home_page_keeps_questions_together_and_links_in_context() -> None:
    page = (ROOT / "web" / "index.html").read_text("utf-8")
    main = page.split("<main")[1].split("</main>")[0]
    ids = ("intro", "query", "question", "hint", "presets", "compare", "result", "invite-text")
    positions = [main.index(f'id="{name}"') for name in ids]
    assert positions == sorted(positions)
    assert "figure.svg" not in main
    assert 'id="how"' not in main
    assert "Click a part" not in main and "Clique na peça" not in main
    assert 'href="real-sources.html"' not in main
    assert "There is no LLM" in page and "Não há LLM" in page
    assert '<a id="intro-ask" href="#query"' in main
    assert 'data-page="machine3d/"' in main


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


def test_data_and_access_distinguishes_project_and_demo_and_links_to_source() -> None:
    page = (ROOT / "web/index.html").read_text("utf-8")
    assert '<link rel="stylesheet" href="access.css">' in page
    assert (ROOT / "web/access.css").is_file()
    assert page.index('id="operation"') < page.index('id="data-access"') < page.index('id="invite-text"')
    access = page.split('<section id="data-access"', 1)[1].split("</section>", 1)[0]
    assert 'data-pt="Dados e acesso">Data and access' in access
    rows = re.findall(r"<li>(.*?)</li>", access, re.DOTALL)
    evidence = (
        ("Project", "Projeto", "retrieval/postgres.py"),
        ("Demo", "Demo", "workshop_api/gate.py"),
        ("Demo", "Demo", "answer/template.py"),
        ("Demo", "Demo", "workshop_api/real.py"),
        ("Demo", "Demo", "workshop_api/limits.py"),
    )
    for row, (en, pt, path) in zip(rows, evidence, strict=True):
        assert f'<span data-pt="{pt}">{en}</span>' in row
        assert re.search(r'<p data-pt="[^"]+">[^<]+</p>', row)
        assert f'href="{CODE}/blob/main/src/equip/{path}"' in row
        assert (ROOT / "src/equip" / path).is_file()
    assert "40 attempts per visitor" in rows[-1] and "40 tentativas por visitante" in rows[-1]
