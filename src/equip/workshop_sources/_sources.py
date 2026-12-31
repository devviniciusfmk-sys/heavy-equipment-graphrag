"""Internal reviewed projections. The two sources are never fed into retrieval."""

import hashlib
import json
import os
import stat
from pathlib import Path
from typing import Any

_FACTS = Path(__file__).with_name("facts.jsonl")
_CASES = Path(__file__).with_name("msha.json")
_FACTS_PIN = "427f40da742a31a031bc1bd890e018b48df5e3c81137a03c2da6b952643622c6"
_CASES_PIN = "24fa5eeedf12d3b8b96a1b30ea203b6d6b1c42dea10e4e093091e4789612aabe"
_LIMIT = 32 * 1024
HAZARDS = frozenset(
    (
        "loader_roll",
        "skid_steer_lift",
        "raised_loader",
        "loader_tire",
        "dozer_motion",
        "excavator_counterweight",
        "loader_counterweight",
    )
)


def _read(path: Path, pin: str) -> bytes:
    """Check the same bytes that will be parsed. Never wait for a pipe."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Invalid source")
        raw = stream.read(_LIMIT + 1)
    if len(raw) > _LIMIT or hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("Invalid source")
    return raw


def sections() -> tuple[dict[str, Any], ...]:
    """Return a fresh, complete internal selection or fail closed."""
    try:
        rows = tuple(json.loads(line) for line in _read(_FACTS, _FACTS_PIN).splitlines())
        if (
            len(rows) == len({row["section_id"] for row in rows}) == 24
            and len({row["pdf_page"] for row in rows}) == 13
            and all(row["origin"] == "real" and row["released"] is False for row in rows)
        ):
            return rows
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise ValueError("G1 selection unavailable")


def catalog() -> dict[str, Any] | None:
    """An unavailable incident catalog disables only the side panel and rule lookup."""
    try:
        data: dict[str, Any] = json.loads(_read(_CASES, _CASES_PIN))
        rows = data["cases"]
        if (
            data["origin"] == "real"
            and len(rows) == len(HAZARDS)
            and {row["hazard"] for row in rows} == HAZARDS
            and all(row["origin"] == "real" for row in rows)
        ):
            return data
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None
