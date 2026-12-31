import hashlib
import json
import re
import struct
from typing import Any

import pytest
from fastapi.testclient import TestClient
from webdemo.server import ROOT, create_demo_app

from equip.ingest import MemoryStore, ingest

PAGE = ROOT / "web" / "machine3d"
FIXTURES = ROOT / "tests" / "fixtures" / "machine3d"
MAP = json.loads((PAGE / "parts-map.json").read_text("utf-8"))
KEYS = [
    "swing-motor-seal", "slew-bearing", "sprocket-nut", "cylinder-gland", "case-bolt",
    "hose-fitting", "brake-disc", "linkage-lock", "spool-cap", "injector",
]


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_demo_app())


@pytest.fixture(scope="module")
def store() -> MemoryStore:
    corpus = MemoryStore()
    ingest(corpus, ROOT / "data")
    return corpus


def ask(client: TestClient, name: str, serial: int | None) -> Any:
    key = next(p["key"] for p in MAP["parts"] if p["name"] == name)
    body = {
        "question_id": f"part-{key}",
        "machine": {"model": MAP["model"], "serial": serial},
    }
    return client.post("/v1/ask", json=body).json()


def test_map_has_the_ten_keys_and_only_current_spec_nodes(store: MemoryStore) -> None:
    assert [part["key"] for part in MAP["parts"]] == KEYS
    for part in MAP["parts"]:
        for node in part["nodes"]:
            assert node.startswith("spec:") and node in store.nodes
            assert not node.endswith(("-old", "-superseded"))


@pytest.mark.parametrize("serial", [4200, 4999, 5000, 5200])
@pytest.mark.parametrize("part", MAP["parts"], ids=KEYS)
def test_engine_reaches_exactly_one_allowed_node(
    client: TestClient, part: dict[str, Any], serial: int
) -> None:
    answer = ask(client, part["name"], serial)
    reached = {step["dst"] for path in answer["paths"] for step in path["steps"]}
    assert answer["status"] == "answered"
    assert len(reached & set(part["nodes"])) == 1


def test_no_serial_is_asked_for(client: TestClient) -> None:
    """A part question with no serial is closed. The engine is not asked."""
    for part in MAP["parts"]:
        response = client.post(
            "/v1/ask",
            json={
                "question_id": f"part-{part['key']}",
                "machine": {"model": MAP["model"], "serial": None},
            },
        )
        assert response.status_code == 403
        assert response.json() == {"detail": "This question is not open"}
        assert "facts" not in response.json()


def test_real_api_has_no_test_marker(client: TestClient) -> None:
    assert "test_data" not in ask(client, "swing motor seal", 5200)


def test_no_value_is_written_in_the_3d_files(store: MemoryStore) -> None:
    text = "".join(
        path.read_text("utf-8") for path in PAGE.rglob("*")
        if path.is_file() and path.suffix in {".html", ".js", ".css", ".json"}
        and "vendor" not in path.parts
    )
    assert not re.search(r"\d\s*(N[·.\s-]?m|kPa)\b", text)
    assert "tests/fixtures" not in text
    blob = (PAGE / "px210.glb").read_bytes()
    assert not re.search(rb"\d\s*(N[\xc2\xb7.\s-]{0,2}m|kPa)\b|torque|pressure", blob[20 : 20 + struct.unpack_from("<I", blob, 12)[0]])


def test_script_never_reads_the_answer_text() -> None:
    script = (PAGE / "machine.js").read_text("utf-8")
    assert not re.search(r"response\??\.text\b", script)


def test_every_fixture_is_marked_and_uses_an_allowed_node(store: MemoryStore) -> None:
    answers = json.loads((FIXTURES / "answers.json").read_text("utf-8"))
    assert len(answers) == len(MAP["parts"]) * len(MAP["serials"])
    for key, answer in answers.items():
        part = next(p for p in MAP["parts"] if p["key"] == key.split("|")[0])
        [fact] = answer["facts"]
        assert answer["test_data"] is True
        assert fact["node_id"] in part["nodes"]
        assert fact["section_id"] in store.sections
        spec = store.nodes[fact["node_id"]].spec
        assert spec is not None
        assert fact["value"] == spec.value


def test_page_is_served(client: TestClient) -> None:
    page = client.get("/machine3d/")
    assert page.status_code == 200
    assert "Do not use on a real machine." in page.text
    assert client.get("/machine3d/parts-map.json").json() == MAP


def test_model_has_one_mesh_and_one_marker_per_part() -> None:
    blob = (PAGE / "px210.glb").read_bytes()
    assert len(blob) <= 1_500_000
    length = struct.unpack_from("<I", blob, 12)[0]
    gltf = json.loads(blob[20 : 20 + length])
    nodes = {node["name"]: node for node in gltf["nodes"]}
    for key in KEYS:
        assert "mesh" in nodes[key]
        assert "normal" in nodes[f"marker-{key}"]["extras"]


def test_three_is_vendored_and_served(client: TestClient) -> None:
    for name in (
        "build/three.module.js",
        "build/three.core.js",
        "examples/jsm/loaders/GLTFLoader.js",
        "examples/jsm/controls/OrbitControls.js",
    ):
        assert client.get(f"/machine3d/vendor/{name}").status_code == 200
    assert (PAGE / "vendor" / "LICENSE").is_file()


def test_document_order_is_serial_parts_machine_answer() -> None:
    html = (PAGE / "index.html").read_text("utf-8")
    ids = ['id="serials"', 'id="picker"', 'id="stage"', 'id="panel-title"']
    assert [html.index(i) for i in ids] == sorted(html.index(i) for i in ids)


def test_real_model_has_the_ten_parts_and_markers() -> None:
    blob = (PAGE / "px210-real.glb").read_bytes()
    assert len(blob) == 3_414_780
    assert hashlib.sha256(blob).hexdigest() == "63cb3bd504b45ac7994ab9afb3f233a51de72ea373d3d8dff9627280bda08d8e"
    length = struct.unpack_from("<I", blob, 12)[0]
    gltf = json.loads(blob[20 : 20 + length])
    nodes = {node["name"]: node for node in gltf["nodes"]}
    for key in KEYS:
        assert "mesh" in nodes[key]
        assert "normal" in nodes[f"marker-{key}"]["extras"]


def test_units_come_from_the_shared_converter() -> None:
    script = (PAGE / "machine.js").read_text("utf-8")
    assert "measured(" in script
    assert "0.737562" not in script


def test_model_is_grey() -> None:
    blob = (PAGE / "px210.glb").read_bytes()
    gltf = json.loads(blob[20 : 20 + struct.unpack_from("<I", blob, 12)[0]])
    for material in gltf["materials"]:
        red, green, blue = material["pbrMetallicRoughness"]["baseColorFactor"][:3]
        assert max(red, green, blue) - min(red, green, blue) < 0.03
