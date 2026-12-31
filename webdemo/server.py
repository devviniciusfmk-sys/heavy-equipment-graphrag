"""Read-only web demo: the site, presets and a separate real-source worker."""

import json
import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.requests import Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from equip.answer import TemplateComposer
from equip.ingest import MemoryStore, ingest
from equip.integration import CorpusAsker
from equip.retrieval import MemoryRetriever
from equip.schemas import Answer, AskRequest
from webdemo.limit import RateLimit
from webdemo.real import real_question

ROOT = Path(__file__).resolve().parents[1]
# Fixed on the server. The request cannot widen it, and internal notes never enter memory.
ACCESS = ("public", "dealer")
# Per client address on /v1/; 0 turns it off.
RATE_LIMIT = 60


class DemoFact(BaseModel):
    node_id: str
    value: float | int
    unit: str
    section_id: str


class DemoMachine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str
    # null: no serial picked yet, and the engine answers that it needs one.
    serial: StrictInt | None


class DemoRequest(BaseModel):
    """What a visitor may send: values from lists and one yes or no. There is no text field."""

    model_config = ConfigDict(extra="forbid")
    question_id: str
    machine: DemoMachine
    # The person says the machine is locked out. It opens no question that is not listed.
    lockout_confirmed: StrictBool = False


class DemoAnswer(Answer):
    """An answer with the manual's names for its graph nodes, and values for a part question."""

    names: dict[str, str] = Field(default_factory=dict)
    facts: list[DemoFact] | None = None


def _json(path: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((ROOT / "web" / path).read_text("utf-8"))
    return data


def question_list() -> tuple[dict[str, str], set[str]]:
    """Every question the demo answers, by ID, and which of those IDs are parts."""
    presets = {q["id"]: q["en"] for q in _json("data/catalog.json")["questions"]}
    parts = _json("machine3d/parts-map.json")
    # "part-" keeps them apart from preset IDs: "sprocket-nut" is in both lists.
    by_part = {"part-" + p["key"]: parts["question"].replace("{name}", p["name"]) for p in parts["parts"]}
    return presets | by_part, set(by_part)


def machine_list() -> list[tuple[str, int]]:
    listed = {
        (machine["model"], version["serial"])
        for machine in _json("data/catalog.json")["machines"]
        for version in machine["versions"]
    }
    parts = _json("machine3d/parts-map.json")
    return sorted(listed | {(parts["model"], serial) for serial in parts["serials"]})


def allowed_pairs() -> set[tuple[str, str, int]]:
    """Question, model and serial the server will ask. Anything else is closed.

    Preset models live only in catalog.json. A part question follows parts-map.json:
    one model and only the serials listed there.
    """
    catalog = _json("data/catalog.json")
    serials = {
        machine["model"]: [int(version["serial"]) for version in machine["versions"]]
        for machine in catalog["machines"]
    }
    pairs = {
        (question["id"], model, serial)
        for question in catalog["questions"]
        for model in question["models"]
        for serial in serials[model]
    }
    parts = _json("machine3d/parts-map.json")
    pairs.update(
        ("part-" + part["key"], parts["model"], int(serial))
        for part in parts["parts"]
        for serial in parts["serials"]
    )
    return pairs


# Only reviewed inputs belong in the demo. Adding a file to data/ cannot publish it.
DEMO_FILES = (
    "manuals/pd90/bulletin.md",
    "manuals/pd90/service-a.md",
    "manuals/pd90/service-b.md",
    "manuals/pd90/service-c.md",
    "manuals/pl150/bulletin.md",
    "manuals/pl150/service-a.md",
    "manuals/pl150/service-b.md",
    "manuals/pl150/service-c.md",
    "manuals/px210/bulletin.md",
    "manuals/px210/service-a.md",
    "manuals/px210/service-b.md",
    "manuals/px210/service-c.md",
    "field/reports.jsonl",
    "parts/catalog.csv",
    "planned_conflict.json",
)


def ingest_public(store: MemoryStore, data_dir: Path) -> None:
    """Stage only the listed files. Do not inspect headers or walk the source tree."""
    root = data_dir.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "data"
        for name in DEMO_FILES:
            source = root / name
            if source.resolve(strict=True) != source or not source.is_file():
                raise ValueError(f"Expected a regular demo file at {name}")
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        ingest(store, dest)


def _facts(store: MemoryStore, answer: Answer) -> list[DemoFact]:
    """Values come from the spec nodes on the answer's own paths, never from its text."""
    if answer.status != "answered":
        return []
    facts: dict[str, DemoFact] = {}
    for step in (step for path in answer.paths for step in path.steps):
        node = store.nodes.get(step.dst)
        spec = node.spec if node else None
        if spec is not None and spec.value is not None and spec.unit:
            facts[step.dst] = DemoFact(
                node_id=step.dst, value=spec.value, unit=spec.unit, section_id=step.section_id
            )
    return list(facts.values())


class SourceSection(BaseModel):
    id: str
    heading: str
    body: str
    document_title: str
    revision: str
    effective: str


def create_demo_app(data_dir: Path = ROOT / "data", rate_limit: int | None = None) -> FastAPI:
    # The access log would write every client address.
    logging.getLogger("uvicorn.access").disabled = True
    limit = RATE_LIMIT if rate_limit is None else rate_limit
    store = MemoryStore()
    ingest_public(store, data_dir)
    corpus = CorpusAsker(MemoryRetriever(store), TemplateComposer())
    questions, parts = question_list()
    open_pairs = allowed_pairs()
    app = FastAPI(title="Service manual demo", docs_url=None, redoc_url=None, openapi_url=None)

    if limit:
        app.add_middleware(RateLimit, limit=limit)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        # The rejected input is not echoed back.
        detail = [{"loc": error["loc"], "msg": error["msg"]} for error in exc.errors()]
        return JSONResponse({"detail": jsonable_encoder(detail)}, status_code=422)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"api": "ok", "store": "memory"}

    app.add_api_route("/v1/real", real_question, methods=["POST", "GET", "HEAD"])

    @app.post("/v1/ask")
    def ask(query: DemoRequest) -> DemoAnswer:
        machine = query.machine
        serial = machine.serial
        text = questions.get(query.question_id)
        if text is None or serial is None or (query.question_id, machine.model, serial) not in open_pairs:
            raise HTTPException(403, "This question is not open")
        request = AskRequest(
            question=text,
            machine={"model": machine.model, "serial": serial},
            clearance=list(ACCESS),
            mode="hybrid",
            lockout_confirmed=query.lockout_confirmed,
        )
        answer = corpus.ask(request)
        steps = [step for path in answer.paths for step in path.steps]
        names = {
            node: store.nodes[node].name
            for step in steps
            for node in (step.src, step.dst)
            if node in store.nodes
        }
        facts = None
        if query.question_id in parts and answer.status == "answered":
            facts = _facts(store, answer)
        return DemoAnswer(**answer.model_dump(), names=names, facts=facts)

    @app.get("/v1/sections/{section_id:path}")
    def section(section_id: str) -> SourceSection:
        found = store.sections.get(section_id)
        document = store.documents.get(found.document_id) if found else None
        if found is None or document is None or found.status != "current":
            raise HTTPException(404, "Section not found")
        if document.access not in ACCESS:
            raise HTTPException(404, "Section not found")
        return SourceSection(
            id=found.id,
            heading=found.heading,
            body=found.body,
            document_title=document.title,
            revision=document.revision,
            effective=document.effective,
        )

    @app.get("/machine3d")
    def machine3d() -> RedirectResponse:
        # Relative, so the address keeps the prefix a proxy has stripped.
        return RedirectResponse("machine3d/")

    # Unknown API paths must not fall through to the static file server.
    app.mount(
        "/v1",
        JSONResponse(
            {"status": "rejected", "reason": "not_found"},
            status_code=404,
            headers={"Cache-Control": "no-store"},
        ),
    )
    app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
    return app


app = create_demo_app()
