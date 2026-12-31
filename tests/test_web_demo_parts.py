import json
import re
from typing import Any

import pytest
from fastapi.testclient import TestClient
from webdemo.record3d import OUTPUT, record
from webdemo.server import ROOT, create_demo_app

PARTS = json.loads((ROOT / "web/machine3d/parts-map.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_demo_app())


def ask(client: TestClient, key: str, serial: int) -> Any:
    machine = {"model": PARTS["model"], "serial": serial}
    body = {"question_id": f"part-{key}", "machine": machine}
    return client.post("/v1/ask", json=body)


@pytest.mark.parametrize("serial", PARTS["serials"])
@pytest.mark.parametrize("part", PARTS["parts"], ids=lambda part: part["key"])
def test_each_part_question_states_one_value_that_the_text_also_states(
    client: TestClient, part: dict[str, Any], serial: int
) -> None:
    answer = ask(client, part["key"], serial).json()
    [fact] = answer["facts"]
    assert fact["node_id"] in part["nodes"]
    assert fact["section_id"] in {citation["section_id"] for citation in answer["citations"]}
    assert answer["safety"]
    stated = re.findall(r"(\d+(?:\.\d+)?) (N·m|kPa)\b", answer["text"])
    assert [(float(value), unit) for value, unit in stated] == [(fact["value"], fact["unit"])]


@pytest.mark.parametrize("part", PARTS["parts"], ids=lambda part: part["key"])
@pytest.mark.parametrize(
    "model_serial",
    [("PD-90", 8210), ("PL-150", 2600), ("PX-210", None)],
)
def test_a_part_question_rejects_another_machine_and_a_missing_serial(
    client: TestClient, part: dict[str, Any], model_serial: tuple[str, int | None]
) -> None:
    model, serial = model_serial
    response = client.post(
        "/v1/ask",
        json={"question_id": f"part-{part['key']}", "machine": {"model": model, "serial": serial}},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "This question is not open"}
    assert "facts" not in response.json()


def test_recorded_parts_are_what_the_engine_answers_now(client: TestClient) -> None:
    saved = json.loads(OUTPUT.read_text("utf-8"))
    assert len(saved["answers"]) == 40
    fresh = record(client)
    assert saved["answers"] == fresh["answers"]
    assert saved["sections"] == fresh["sections"]
