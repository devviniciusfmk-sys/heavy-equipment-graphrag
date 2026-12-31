import json
import re
from typing import Any

import pytest
from fastapi.testclient import TestClient
from webdemo.evaluation import build
from webdemo.record import load_catalog, record
from webdemo.server import ROOT, create_demo_app

from equip.ingest import MemoryStore, ingest
from equip.integration import CorpusAsker
from tests.test_web_lockout import GATED, REFUSAL


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_demo_app())


def saved(name: str) -> Any:
    return json.loads((ROOT / "web" / "data" / name).read_text("utf-8"))


def test_recorded_answers_are_what_the_engine_says_today(client: TestClient) -> None:
    recorded = saved("recorded.json")
    assert re.fullmatch(r"[0-9a-f]{40}", recorded.pop("commit"))
    assert recorded == record(client)


def test_only_preset_questions_are_recorded_and_all_are_answered() -> None:
    presets = {question["id"] for question in load_catalog()["questions"]}
    entries = saved("recorded.json")["answers"].values()
    assert {entry["request"]["question_id"] for entry in entries} == presets
    assert all(entry["response"]["status"] == "answered" for entry in entries)


def test_the_six_gated_recordings_keep_the_refusal_beside_the_answer(client: TestClient) -> None:
    seen: set[tuple[str, str, int]] = set()
    for key, entry in saved("recorded.json")["answers"].items():
        request = entry["request"]
        machine = request["machine"]
        pair = (request["question_id"], machine["model"], machine["serial"])
        assert entry["response"]["refusal"] is None, key
        if pair not in GATED:
            assert "unconfirmed" not in entry, key
            assert request.get("lockout_confirmed", False) is False, key
            continue
        seen.add(pair)
        plain = {"question_id": pair[0], "machine": machine}
        assert request == {**plain, "lockout_confirmed": True}, key
        assert set(entry["unconfirmed"]) == {"request", "response"}, key
        refused = entry["unconfirmed"]["request"]
        assert refused.get("lockout_confirmed", False) is False, key
        assert {k: v for k, v in refused.items() if k != "lockout_confirmed"} == plain, key
        assert entry["unconfirmed"]["response"] == {**REFUSAL, "latency_ms": 0}, key
        today = client.post("/v1/ask", json=refused).json()
        assert {**today, "latency_ms": 0} == entry["unconfirmed"]["response"], key
    assert seen == GATED


SPROCKET: dict[str, Any] = {"question_id": "sprocket-nut", "machine": {"model": "PX-210", "serial": 5200}}


@pytest.mark.parametrize("mode", ["text", "graph", "hybrid"])
def test_the_caller_cannot_choose_text_or_graph(client: TestClient, mode: str) -> None:
    response = client.post("/v1/ask", json={**SPROCKET, "mode": mode})
    assert response.status_code == 422


def test_the_server_asks_in_hybrid_only(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    real = CorpusAsker.ask

    def spy(self: CorpusAsker, request: Any) -> Any:
        seen.append(request.mode)
        return real(self, request)

    monkeypatch.setattr(CorpusAsker, "ask", spy)
    response = TestClient(create_demo_app(rate_limit=0)).post("/v1/ask", json=SPROCKET)
    assert response.status_code == 200
    assert seen == ["hybrid"]


def test_request_cannot_change_access(client: TestClient) -> None:
    for clearance in (["internal"], ["public"], []):
        response = client.post("/v1/ask", json={**SPROCKET, "clearance": clearance})
        assert response.status_code == 422


def test_internal_sections_are_not_served(client: TestClient) -> None:
    corpus = MemoryStore()
    ingest(corpus, ROOT / "data")
    internal = [
        section.id
        for section in corpus.sections.values()
        if corpus.documents[section.document_id].access == "internal"
    ]
    assert internal
    for section_id in internal:
        assert client.get(f"/v1/sections/{section_id.replace('#', '%23')}").status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {**SPROCKET, "question": "What is the torque on the sprocket nut?"},
        {**SPROCKET, "text": "The machine is still running."},
        {**SPROCKET, "machine": {**SPROCKET["machine"], "note": "running"}},
        {"question": "What is the torque on the sprocket nut?", "machine": SPROCKET["machine"]},
        {**SPROCKET, "machine": {"model": "PX-210", "serial": "5200"}},
    ],
)
def test_no_text_field_and_no_extra_field_is_accepted(
    client: TestClient, body: dict[str, Any]
) -> None:
    response = client.post("/v1/ask", json=body)
    assert response.status_code == 422
    assert "running" not in response.text


@pytest.mark.parametrize(
    "change",
    [
        {"question_id": "sprocket-nut "},
        {"question_id": "Sprocket-Nut"},
        {"question_id": "What is the torque on the sprocket nut?"},
        {"machine": {"model": "PX-210", "serial": 5201}},
        {"machine": {"model": "PX-210", "serial": 123}},
        {"machine": {"model": "px-210", "serial": 5200}},
        {"machine": {"model": "PD-90", "serial": 5200}},
        {"machine": {"model": "PX-210", "serial": None}},
    ],
)
def test_only_listed_values_are_answered(client: TestClient, change: dict[str, Any]) -> None:
    response = client.post("/v1/ask", json={**SPROCKET, **change})
    assert response.status_code == 403
    assert response.json() == {"detail": "This question is not open"}


@pytest.mark.parametrize("path", ["/ask", "/docs", "/redoc", "/openapi.json", "/v1/openapi.json"])
def test_other_doors_are_off(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404
    assert client.post(path, json={}).status_code in (404, 405)


@pytest.mark.parametrize("path", ["/v1/field-reports", "/v1/field-reports/x/review"])
def test_write_routes_are_not_exposed(client: TestClient, path: str) -> None:
    assert client.post(path, json={}).status_code in (404, 405)


@pytest.mark.parametrize("path", ["/", "/how.html", "/evaluation.html"])
def test_no_footer_says_the_published_code_is_older(client: TestClient, path: str) -> None:
    footer = client.get(path).text.split("<footer", 1)[1].split("</footer>", 1)[0]
    assert "This demo runs a newer version than the code published on GitHub." not in footer
    assert "Esta demonstração roda uma versão mais nova" not in footer
    assert "newer version" not in footer and "versão mais nova" not in footer


def test_page_links_to_the_author_and_the_code_at_both_ends(client: TestClient) -> None:
    page = client.get("/").text
    header = page.split("<header>")[1].split("</header>")[0]
    footer = page.split("<footer")[1].split("</footer>")[0]
    for part in (header, footer):
        assert 'href="https://ambern.dev"' in part
        assert 'href="https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag"' in part


def test_evaluation_data_comes_from_the_official_result() -> None:
    data = saved("evaluation.json")
    assert data == build()
    assert data["source"] == "evals/results/round-3.json"


def test_evaluation_matches_the_official_report() -> None:
    report = (ROOT / "evals/results/round-3.md").read_text("utf-8")
    data = saved("evaluation.json")
    assert data["commit"] in report
    after = report.split("## Answer after confirmation by split", 1)[1].split("## Both stages")[0]
    for split, modes in data["splits"].items():
        summary = report.split(f"(`{split}`)", 1)[1].split("##", 1)[0]
        for mode, row in modes.items():
            line = " | ".join(row["first"].values())
            assert f"| {mode.title()} | {line} |" in summary
            # The second split table reports outcome, strict correctness and forbidden values.
            confirmed = row["confirmed"]
            assert re.search(
                rf"^\| {split} \| {mode} \| [^|]+ \| {confirmed['correct']} "
                rf"\| {confirmed['wrong_value']} \|$", after, re.MULTILINE,
            )
