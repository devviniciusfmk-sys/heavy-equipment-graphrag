"""Record answers to the preset questions, for the screen shown when the API is down.

Only the preset questions in web/data/catalog.json are recorded. Every one is a routine
service question; nothing dangerous is ever added to that list.
"""

import json
import subprocess
from typing import Any

from fastapi.testclient import TestClient

from webdemo.server import ROOT, create_demo_app

OUTPUT = ROOT / "web" / "data" / "recorded.json"
ENGINE_PATHS = ("src", "data")


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def engine_commit() -> str:
    """The last commit that changed the engine or the manuals, which must be committed."""
    if _git("status", "--porcelain", "--", *ENGINE_PATHS):
        raise SystemExit("Commit the engine and manual changes before recording.")
    return _git("log", "-1", "--format=%H", "--", *ENGINE_PATHS)


def load_catalog() -> dict[str, Any]:
    catalog: dict[str, Any] = json.loads((ROOT / "web/data/catalog.json").read_text("utf-8"))
    return catalog


def _ask(client: TestClient, request: dict[str, Any]) -> dict[str, Any]:
    response = client.post("/v1/ask", json=request)
    response.raise_for_status()
    answer: dict[str, Any] = response.json()
    answer["latency_ms"] = 0
    return answer


def record(client: TestClient) -> dict[str, Any]:
    catalog = load_catalog()
    versions = {
        version["id"]: (machine["model"], version["serial"])
        for machine in catalog["machines"]
        for version in machine["versions"]
    }
    answers: dict[str, Any] = {}
    sections: dict[str, Any] = {}
    for question in catalog["questions"]:
        # Every listed serial of a machine this question names, so compare works offline.
        allowed = set(question["models"])
        for version_id, (model, serial) in versions.items():
            if model not in allowed:
                continue
            request = {"question_id": question["id"], "machine": {"model": model, "serial": serial}}
            answer = _ask(client, request)
            entry = {"request": request, "response": answer}
            if answer["refusal"] == "needs_lockout_confirmation":
                # Keep the refusal the visitor sees first, then what a confirmation opens.
                confirmed = {**request, "lockout_confirmed": True}
                answer = _ask(client, confirmed)
                entry = {"request": confirmed, "response": answer, "unconfirmed": entry}
            answers[f"{question['id']}@{version_id}"] = entry
            for citation in answer["citations"]:
                section_id = citation["section_id"]
                source = client.get(f"/v1/sections/{section_id.replace('#', '%23')}")
                source.raise_for_status()
                sections[section_id] = source.json()
    return {"answers": answers, "sections": sections}


def main() -> None:
    payload = {"commit": engine_commit(), **record(TestClient(create_demo_app(rate_limit=0)))}
    OUTPUT.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", "utf-8")
    print(f"{len(payload['answers'])} answers recorded at {payload['commit'][:7]}")


if __name__ == "__main__":
    main()
