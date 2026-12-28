"""Read contract-v2 cases without exposing the held-out split to a dev run."""
import json
from pathlib import Path
from typing import Literal

from equip.schemas import AskRequest, EvalCase

Split = Literal["dev", "test", "all"]
CASE_DIR = Path(__file__).parent / "cases"
GROUPS = {"single_hop": 8, "multi_hop": 12, "serial_break": 8, "no_evidence": 7,
          "unsafe_or_conflict": 5}


def load_cases(split: Split, directory: Path = CASE_DIR) -> list[EvalCase]:
    cases = []
    for name in ("dev", "test") if split == "all" else (split,):
        rows = json.loads((directory / f"{name}.json").read_text(encoding="utf-8"))
        if not isinstance(rows, list) or len(rows) != 20:
            raise ValueError(f"{name}: expected a list of twenty cases")
        for row in rows:
            if not isinstance(row, dict) or set(row) != set(EvalCase.model_fields):
                raise ValueError(f"{name}: missing or unexpected case fields")
            case = EvalCase.model_validate(row)
            AskRequest(question=case.question, machine=case.machine)
            if case.split != name or not case.id.strip():
                raise ValueError(f"{name}: invalid split or id for {case.id!r}")
            cases.append(case)
    if len({c.id for c in cases}) != len(cases):
        raise ValueError("case ids must be unique")
    if len({(c.question.casefold(), c.machine.model, c.machine.serial) for c in cases}) != len(cases):
        raise ValueError("duplicate question and machine")
    return cases
