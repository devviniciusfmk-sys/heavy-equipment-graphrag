"""Every question ID with every listed machine, written to a CSV for a person to read.

python -m webdemo.answer_list OUTPUT.csv
"""

import csv
import re
import sys
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from webdemo.server import create_demo_app, machine_list, question_list

COLUMNS = ["question_id", "question", "model", "serial", "status", "answer", "document", "section"]
US = {"N·m": (0.737562, "lb-ft"), "kPa": (0.145038, "psi")}


def measured(text: str) -> str:
    """The same rule as measured() in web/base.js."""

    def converted(match: re.Match[str]) -> str:
        factor, unit = US[match[2]]
        return f"{match[0]} ({int(float(match[1]) * factor + 0.5)} {unit}, converted)"

    return re.sub(r"(\d+(?:\.\d+)?) (N·m|kPa)(?!\w)", converted, text)


def rows(client: TestClient) -> list[dict[str, Any]]:
    listed = []
    for question_id, question in question_list()[0].items():
        for model, serial in machine_list():
            request = {"question_id": question_id, "machine": {"model": model, "serial": serial}}
            response = client.post("/v1/ask", json=request)
            if response.status_code == 403:
                listed.append(
                    {
                        "question_id": question_id,
                        "question": question,
                        "model": model,
                        "serial": serial,
                        "status": "closed",
                        "answer": "",
                        "document": "",
                        "section": "",
                    }
                )
                continue
            answer = response.raise_for_status().json()
            ids = dict.fromkeys(c["section_id"] for c in answer["citations"])
            sources = [
                client.get("/v1/sections/" + i.replace("#", "%23")).raise_for_status().json()
                for i in ids
            ]
            warnings = [f"WARNING {line}" for line in answer["safety"]]
            listed.append(
                {
                    "question_id": question_id,
                    "question": question,
                    "model": model,
                    "serial": serial,
                    "status": answer["refusal"] or answer["status"],
                    "answer": measured(" ".join([*warnings, *answer["text"].split("\n")])),
                    "document": "; ".join(dict.fromkeys(s["document_title"] for s in sources)),
                    "section": "; ".join(s["heading"] for s in sources),
                }
            )
    return listed


def main() -> None:
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    listed = rows(TestClient(create_demo_app(rate_limit=0)))
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS)
        writer.writeheader()
        writer.writerows(listed)
    print(f"{len(listed)} rows in {output}")


if __name__ == "__main__":
    main()
