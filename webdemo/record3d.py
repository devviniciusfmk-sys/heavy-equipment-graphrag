"""Record the part questions of the 3D page, for when the API is down.

Every entry is the engine's own answer, asked for the questions in web/machine3d/parts-map.json.
"""

import json
from typing import Any
from urllib.parse import quote

from fastapi.testclient import TestClient

from webdemo.record import engine_commit
from webdemo.server import ROOT, create_demo_app

OUTPUT = ROOT / "web" / "data" / "recorded3d.json"


def record(client: TestClient) -> dict[str, Any]:
    parts = json.loads((ROOT / "web/machine3d/parts-map.json").read_text("utf-8"))
    answers: dict[str, Any] = {}
    for part in parts["parts"]:
        for serial in parts["serials"]:
            machine = {"model": parts["model"], "serial": serial}
            request = {"question_id": "part-" + part["key"], "machine": machine}
            response = client.post("/v1/ask", json=request)
            response.raise_for_status()
            answer = response.json()
            answer["latency_ms"] = 0
            answers[f"{part['key']}|{serial}"] = answer
    cited = sorted({f["section_id"] for a in answers.values() for f in a.get("facts", [])})
    # The page shows the manual's title and revision next to a recorded value too.
    sections = {
        section_id: client.get("/v1/sections/" + quote(section_id, safe="")).raise_for_status().json()
        for section_id in cited
    }
    return {"answers": answers, "sections": sections}


def main() -> None:
    payload = {"commit": engine_commit(), **record(TestClient(create_demo_app(rate_limit=0)))}
    OUTPUT.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", "utf-8")
    print(f"{len(payload['answers'])} answers recorded at {payload['commit'][:7]}")


if __name__ == "__main__":
    main()
