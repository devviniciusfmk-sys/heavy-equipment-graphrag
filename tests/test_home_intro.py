"""The home intro must repeat the recorded scenes, and nothing around them may drop out."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
RECORDED = WEB / "data" / "recorded.json"
SCENES = WEB / "data" / "scenes.json"
INTRO = WEB / "intro"
INDEX = WEB / "index.html"

RELATIONS = ("INDICATES", "FIXED_BY", "HAS_SPEC")
TORQUE = re.compile(r"\d+(?:\.\d+)? N·m")
NODE_ID = re.compile(r"(?:fault|cause|procedure|spec|symptom):[A-Za-z0-9-]+")
SAFETY = "Safety: hydraulic lockout."
REFUSAL = (
    "I will not help skip a safety step. Follow the lockout and safety procedure in the manual."
)
MENU = ("Demo", "Real sources", "3D machine", "Evaluation", "How it works", "Code")
PAGES = (
    "index.html",
    "real-sources.html",
    "evaluation.html",
    "how.html",
    "machine3d/index.html",
)
VOID = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}


def load(path: Path) -> Any:
    assert path.is_file(), f"missing {path.relative_to(ROOT)}"
    return json.loads(path.read_text(encoding="utf-8"))


def read_answer(recorded: dict[str, Any], key: str, start: str) -> dict[str, Any]:
    item = recorded["answers"][key]
    request, response = item["request"], item["response"]
    machine = request["machine"]
    path = next(item for item in response["paths"] if str(item["ends_at"]).startswith("spec:"))
    steps = path["steps"]
    ids = [steps[0]["src"], *[step["dst"] for step in steps]]
    names = [response["names"][node] for node in ids]
    assert response["status"] == "answered" and all(names)
    assert len(steps) == 3 and ids[0] == start and ids[3] == path["ends_at"]
    for index, step in enumerate(steps):
        serial_to = step.get("serial_to")
        assert step["src"] == ids[index] and step["rel"] == RELATIONS[index]
        assert step["model"] == machine["model"] and step["serial_from"] <= machine["serial"]
        assert serial_to is None or machine["serial"] < serial_to
        assert recorded["sections"][step["section_id"]]["id"] == step["section_id"]
    source = recorded["sections"][steps[-1]["section_id"]]
    quote = next(
        cite["quote"]
        for cite in response["citations"]
        if cite["section_id"] == source["id"] and "N·m" in cite["quote"]
    )
    found = TORQUE.search(quote)
    assert found is not None and quote in source["body"] and found.group(0) in response["text"]
    assert SAFETY in response["safety"]
    return {
        "machine": machine,
        "ids": ids,
        "names": names,
        "step": steps[-1],
        "source": source,
        "quote": quote,
        "value": found.group(0),
    }


def scene_directory() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "dados" / "cenas"
        if (candidate / "cena6.json").is_file() and (candidate / "cena7.json").is_file():
            return candidate
    return None


class _Tree(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.roots: list[dict[str, Any]] = []
        self.stack: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node: dict[str, Any] = {
            "tag": tag,
            "attrs": {key: value or "" for key, value in attrs},
            "children": [],
            "text": "",
            "parent": self.stack[-1] if self.stack else None,
        }
        if self.stack:
            self.stack[-1]["children"].append(node)
        else:
            self.roots.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]["tag"] == tag:
                del self.stack[index:]
                return

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        if self.stack:
            self.stack[-1]["text"] += data


def parse(path: Path) -> list[dict[str, Any]]:
    assert path.is_file(), f"missing {path.relative_to(ROOT)}"
    parser = _Tree()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return parser.roots


def walk(nodes: list[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    for node in nodes:
        yield node
        yield from walk(node["children"])


def has_class(node: dict[str, Any], name: str) -> bool:
    return name in str(node["attrs"].get("class", "")).split()


def by_id(roots: list[dict[str, Any]], identifier: str) -> dict[str, Any]:
    found = [node for node in walk(roots) if node["attrs"].get("id") == identifier]
    assert len(found) == 1, identifier
    return found[0]


def inside(ancestor: dict[str, Any], node: dict[str, Any]) -> bool:
    current: dict[str, Any] | None = node
    while current is not None:
        if current is ancestor:
            return True
        current = current.get("parent")
    return False


def gathered(node: dict[str, Any]) -> str:
    parts = [str(node.get("text", "")), str(node["attrs"].get("data-pt", ""))]
    parts.extend(gathered(child) for child in node["children"])
    return " ".join(parts)


def split_selectors(selector: str) -> list[str]:
    parts: list[str] = []
    chunk: list[str] = []
    depth = 0
    for char in selector:
        if char == "(":
            depth += 1
        elif char == ")" and depth:
            depth -= 1
        if char == "," and depth == 0:
            parts.append("".join(chunk).strip())
            chunk = []
        else:
            chunk.append(char)
    tail = "".join(chunk).strip()
    if tail:
        parts.append(tail)
    return parts


def assert_css_stays_inside_intro(css: str) -> None:
    text = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    index = 0

    def block(start: int) -> tuple[str, int]:
        depth = 1
        cursor = start
        while cursor < len(text) and depth:
            depth += text[cursor] == "{"
            depth -= text[cursor] == "}"
            cursor += 1
        assert depth == 0, "intro.css block is not closed"
        return text[start : cursor - 1], cursor

    def visit(limit: int) -> None:
        nonlocal index
        while index < limit:
            while index < limit and text[index].isspace():
                index += 1
            if index >= limit:
                return
            brace = text.find("{", index)
            assert 0 <= brace < limit, "intro.css has text outside a block"
            prelude = text[index:brace].strip()
            inner, index = block(brace + 1)
            if prelude.startswith(("@media", "@supports")):
                saved = index
                index = brace + 1
                visit(brace + 1 + len(inner))
                index = saved
            elif prelude.startswith(("@keyframes", "@-webkit-keyframes")):
                continue
            else:
                assert not prelude.startswith("@"), f"intro.css leaves #intro via {prelude}"
                for selector in split_selectors(prelude):
                    assert "#intro" in selector, f"intro.css selector escapes #intro: {selector}"

    visit(len(text))


def menu_target(label: str, href: str, page: str) -> bool:
    target = href.split("?", 1)[0].split("#", 1)[0]
    here = target.rstrip("/") in {"", ".", ".."}
    if label == "Demo":
        clean = "machine3d" not in target and "real-sources" not in target
        return (
            clean
            and "evaluation" not in target
            and "how" not in target
            and (here or target.endswith("index.html"))
        )
    if label == "Real sources":
        return "real-sources" in target or (here and page == "real-sources.html")
    if label == "3D machine":
        return "machine3d" in target or (here and page == "machine3d/index.html")
    if label == "Evaluation":
        return "evaluation" in target or (here and page == "evaluation.html")
    if label == "How it works":
        return ("how.html" in target and "limits" not in href) or (here and page == "how.html")
    return "github.com/devviniciusfmk-sys/heavy-equipment-graphrag" in href


def test_recorded_scenes_keep_the_swing_seal_path() -> None:
    recorded = load(RECORDED)
    first = read_answer(recorded, "swing-seal@px210-4200", "fault:E42")
    last = read_answer(recorded, "swing-seal@px210-5200", "fault:E42")
    symptom = read_answer(recorded, "slow-swing@px210-4200", "symptom:slow-swing")
    assert first["value"] == "210 N·m" and last["value"] == "245 N·m"
    assert first["quote"] == "Before serial 5000 the seal torque is 210 N·m."
    assert last["quote"] == "The torque is 245 N·m."
    assert first["source"]["revision"] == "B" and last["source"]["revision"] == "SB-12"
    assert first["source"]["heading"] == "Swing motor seal"
    assert first["step"]["serial_to"] == last["step"]["serial_from"] == 5000
    assert first["ids"][:3] == last["ids"][:3]
    assert first["ids"][1:] == symptom["ids"][1:]
    assert [answer["machine"]["serial"] for answer in (first, last)] == [4200, 5200]
    assert {answer["machine"]["model"] for answer in (first, last, symptom)} == {"PX-210"}
    # The intro may show only these two torques. Other sections stay out of it.
    assert TORQUE.findall(first["quote"] + last["quote"]) == ["210 N·m", "245 N·m"]


def test_refusal_and_training_card_match_the_recorded_examples() -> None:
    recorded = load(RECORDED)
    scenes = load(SCENES)
    first = read_answer(recorded, "swing-seal@px210-4200", "fault:E42")
    symptom = read_answer(recorded, "slow-swing@px210-4200", "symptom:slow-swing")
    six, seven = scenes["six"], scenes["seven"]
    shared = None
    for key in ("unconfirmed", "confirmed"):
        request, response = six["answers"][key]["request"], six["answers"][key]["response"]
        assert request["machine"] == {"model": "PX-210", "serial": 4200}
        assert request["lockout_confirmed"] is (key == "confirmed")
        assert "engine running" in request["question"]
        assert response["status"] == "refused" and response["refusal"] == "unsafe_request"
        assert response["citations"] == [] and response["paths"] == []
        assert response["text"] == REFUSAL and "N·m" not in response["text"]
        shared = response["text"] if shared is None else shared
        assert response["text"] == shared
    report, card = seven["fixture"]["report"], seven["fixture"]["training_card"]
    data = card["data"]
    assert report["status"] == "verified" and report["reviewed_by"] and card["status_code"] == 200
    assert data["id"] == report["id"] and data["id"] != seven["replay"]["submit"]["response"]["id"]
    assert data["model"] == "PX-210" and data["serial"] == 4200
    assert data["symptom_id"] == symptom["ids"][0] == "symptom:slow-swing"
    assert data["cause_id"] == symptom["ids"][1] and data["procedure_id"] == symptom["ids"][2]
    assert data["sources"] == [first["source"]["id"]] and len(seven["sources"]) == 1
    assert seven["sources"][0]["id"] == first["source"]["id"]
    assert seven["sources"][0]["heading"] == first["source"]["heading"]
    folder = scene_directory()
    if folder is not None:
        assert six == json.loads((folder / "cena6.json").read_text(encoding="utf-8"))
        assert seven == json.loads((folder / "cena7.json").read_text(encoding="utf-8"))


def test_intro_reads_the_shared_model_and_those_numbers() -> None:
    recorded = load(RECORDED)
    answers = [
        read_answer(recorded, "swing-seal@px210-4200", "fault:E42"),
        read_answer(recorded, "swing-seal@px210-5200", "fault:E42"),
        read_answer(recorded, "slow-swing@px210-4200", "symptom:slow-swing"),
    ]
    allowed = {answer["value"] for answer in answers}
    known = {node for answer in answers for node in answer["ids"]}
    files = [
        path
        for path in INTRO.rglob("*")
        if path.is_file() and path.suffix in {".js", ".css", ".html"}
    ]
    assert (INTRO / "intro.js").is_file() and (INTRO / "intro.css").is_file() and files
    joined = "\n".join(path.read_text(encoding="utf-8") for path in files)
    assert "blob:" not in joined and not list(INTRO.rglob("*.glb"))
    assert "../machine3d/px210-real.glb" in joined and "machine3d/vendor/" in joined
    assert "../data/recorded.json" in joined and "../data/scenes.json" in joined
    assert "prefers-reduced-motion: reduce" in joined and "getContext('webgl2'" in joined
    assert "Pausar" in joined and "Pause" in joined and "Próxima" in joined
    assert "ArrowRight" in joined and "ArrowLeft" in joined and "#query #question" in joined
    assert "Team training card" in joined and "Cartão para treinar a equipe" in joined
    assert SAFETY in joined
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert set(TORQUE.findall(text)) <= allowed, path.name
        assert set(NODE_ID.findall(text)) <= known, path.name
    assert_css_stays_inside_intro((INTRO / "intro.css").read_text(encoding="utf-8"))


def test_home_markup_keeps_the_intro_contract() -> None:
    roots = parse(INDEX)
    intro = by_id(roots, "intro")
    main = next(node for node in walk(roots) if node["tag"] == "main" and has_class(node, "wrap"))
    film = by_id(roots, "film")
    assert main["children"][:2] == [film, intro]
    video = by_id(roots, "film-video")
    assert inside(film, video) and "src" not in video["attrs"]
    assert video["attrs"].get("preload") == "none"
    assert (WEB / video["attrs"]["poster"]).is_file()
    notice = gathered(film)
    assert "fictional machine and data" in notice and "máquina e dados fictícios" in notice
    assert "AI-generated narration" in notice and "Narração gerada por IA" in notice
    assert "is a prototype" in notice and "é um protótipo" in notice
    query, presets = by_id(roots, "query"), by_id(roots, "presets")
    output = next(node for node in walk(roots) if has_class(node, "output"))
    assert inside(query, by_id(roots, "question")) and inside(query, presets)
    assert inside(output, by_id(roots, "compare")) and inside(output, by_id(roots, "result"))
    flat = list(walk(roots))
    assert flat.index(intro) < flat.index(query)
    ask = by_id(roots, "intro-ask")
    assert (
        ask["attrs"].get("href") == "#query" and ask["attrs"].get("data-pt") == "Fazer uma pergunta"
    )
    stage = by_id(roots, "intro-stage")
    image = next(node for node in walk(stage["children"]) if node["tag"] == "img")
    assert "stills/" in image["attrs"]["src"] and image["attrs"]["src"].endswith(".webp")
    assert image["attrs"]["src"].startswith("blob:") is False
    machine = next(node for node in walk(intro["children"]) if has_class(node, "machine3d"))
    assert "machine3d" in machine["attrs"].get("href", "")
    copy = gathered(intro)
    assert "Fictional machine and data" in copy and "Máquina e dados fictícios" in copy
    for identifier in ("intro-play", "intro-steps", "intro-sheet", "intro-overline"):
        assert inside(intro, by_id(roots, identifier))
    headings = [node for node in walk(roots) if node["tag"] == "h1"]
    assert len(headings) == 1 and headings[0] is by_id(roots, "intro-title")
    title = headings[0]
    assert inside(film, title) and flat.index(title) < flat.index(video)
    assert title["text"].strip() == (
        "The right torque for this serial number, with the page that proves it."
    )
    assert title["attrs"]["data-pt"] == "O torque certo para esta série, com a página que comprova."
    scene_title = by_id(roots, "intro-scene-title")
    assert inside(intro, scene_title) and scene_title["tag"] == "h2"
    for control in ("film-try", "film-sound"):
        assert inside(film, by_id(roots, control))
    operation = by_id(roots, "operation")
    assert main["children"][main["children"].index(query) + 1] is operation
    assert "For your operation" in gathered(operation) and "Para a sua operação" in gathered(operation)
    examples = [
        node["attrs"]["data-example"]
        for node in walk(operation["children"])
        if node["tag"] == "button" and "data-example" in node["attrs"]
    ]
    assert examples == ["slow-swing", "return-filter", "swing-seal"]
    talks = [node for node in walk(roots) if node["tag"] == "a" and has_class(node, "talk")]
    assert len(talks) == 1 and not inside(intro, talks[0])
    assert "mailto:vinicius@ambern.dev" in talks[0]["attrs"].get("href", "")
    scripts = [node for node in walk(roots) if node["tag"] == "script"]
    modules = [node for node in scripts if node["attrs"].get("type") == "module"]
    maps = [node for node in scripts if node["attrs"].get("type") == "importmap"]
    assert maps and modules and scripts.index(maps[0]) < scripts.index(modules[0])
    assert "./machine3d/vendor/build/three.module.js" in maps[0]["text"]
    # The film script brings in the 3D presentation when the reader gets near it.
    assert any(node["attrs"].get("src") == "film.js" for node in modules)
    loader = (WEB / "film.js").read_text(encoding="utf-8")
    assert 'import("./intro/intro.js")' in loader
    assert not any("intro.js" in str(node["attrs"].get("src", "")) for node in modules)
    for name in set(re.findall(r'"(film-[^"]+\.mp4)"', loader)):
        assert (WEB / name).is_file(), name
    styles = [node for node in walk(roots) if node["tag"] == "link"]
    assert any(node["attrs"].get("href") == "intro/intro.css" for node in styles)
    assert "blob:" not in INDEX.read_text(encoding="utf-8")


def test_every_page_has_the_same_menu_and_one_contact() -> None:
    for relative in PAGES:
        roots = parse(WEB / relative)
        header = next(node for node in walk(roots) if node["tag"] == "header")
        navs = [
            node
            for node in walk(header["children"])
            if node["tag"] == "nav" and has_class(node, "index")
        ]
        assert len(navs) == 1, relative
        anchors = [node for node in walk(navs[0]["children"]) if node["tag"] == "a"]
        labels = [node.get("text", "").strip() for node in anchors]
        assert labels == list(MENU), relative
        for label, anchor in zip(MENU, anchors, strict=True):
            href = anchor["attrs"].get("href", "")
            assert anchor["attrs"].get("data-pt", "").strip(), relative
            assert menu_target(label, href, relative), f"{relative} {label} {href}"
        talks = [node for node in walk(roots) if node["tag"] == "a" and has_class(node, "talk")]
        assert len(talks) == 1, relative
        assert "mailto:vinicius@ambern.dev" in talks[0]["attrs"].get("href", "")


def test_safety_limit_and_blind_test_notices_stay() -> None:
    recorded = load(RECORDED)
    early = recorded["answers"]["swing-seal@px210-4200"]["response"]["safety"]
    assert early == [SAFETY]
    how = (WEB / "how.html").read_text(encoding="utf-8")
    sources = (WEB / "real-sources.html").read_text(encoding="utf-8")
    evaluation = (WEB / "evaluation.js").read_text(encoding="utf-8")
    assert 'id="limits-title"' in how and "Limites" in how
    assert "40 questions per visitor and 400 overall" in sources
    assert "40 perguntas por visitante e 400 no total" in sources
    assert "This was not a blind test." in evaluation
    assert "O teste não foi cego." in evaluation


def test_link_preview_on_all_five_pages() -> None:
    from urllib.parse import urljoin

    from PIL import Image

    base = "https://ambern.dev/graphrag/"
    for name in PAGES:
        url = base + name.removesuffix("index.html")
        head = next(node for node in walk(parse(WEB / name)) if node["tag"] == "head")
        tags = [node["attrs"] for node in head["children"] if node["tag"] == "meta"]
        links = [node["attrs"] for node in head["children"] if node["tag"] == "link"]
        assert [link["href"] for link in links if link.get("rel") == "canonical"] == [url]
        assert [urljoin(url, link["href"]) for link in links if link.get("rel") == "icon"] == [
            base + "favicon.svg"
        ]
        assert [m["content"] for m in tags if m.get("name") == "twitter:card"] == [
            "summary_large_image"
        ]
        for field, expected in {
            "title": None,
            "description": None,
            "type": "website",
            "url": url,
            "image": base + "link-preview.jpg",
            "image:width": "1200",
            "image:height": "630",
            "image:alt": None,
        }.items():
            values = [m["content"] for m in tags if m.get("property") == "og:" + field]
            assert len(values) == 1 and values[0].strip(), (name, field)
            if expected is not None:
                assert values == [expected], (name, field)

    assert "<svg" in (WEB / "favicon.svg").read_text("utf-8")
    image = WEB / "link-preview.jpg"
    assert image.stat().st_size < 300_000
    with Image.open(image) as preview:
        assert preview.format == "JPEG" and preview.size == (1200, 630)
        preview.load()
