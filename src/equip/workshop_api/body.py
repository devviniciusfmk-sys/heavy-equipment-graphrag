"""Strict JSON bodies. Invalid types and extra fields are rejected, not coerced."""

from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass
from typing import Never

from equip.workshop_api.limits import Limits

_CONTROLS = set(range(32)) | {127}
_FIELDS = frozenset({"question", "language", "model", "serial", "lockout_confirmed", "body"})


@dataclass(frozen=True, slots=True)
class Problem:
    reason: str
    field: str = "body"

    def __post_init__(self) -> None:
        if self.field not in _FIELDS:
            object.__setattr__(self, "field", "body")


@dataclass(frozen=True, slots=True)
class PagesBody:
    question: str


@dataclass(frozen=True, slots=True)
class RealBody:
    question: str
    language: str


@dataclass(frozen=True, slots=True)
class FictionalBody:
    question: str
    lockout_confirmed: bool
    model: str | None
    serial: int | None


class _DuplicateKey(Exception):
    pass


def _pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)) or any(type(key) is not str for key in keys):
        raise _DuplicateKey
    return dict(pairs)


def _nonfinite(_value: str) -> Never:
    raise ValueError


def read_object(raw: bytes) -> dict[str, object] | Problem:
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        return Problem("invalid_request", "body")
    try:
        value = json.loads(text, object_pairs_hook=_pairs, parse_constant=_nonfinite)
    except _DuplicateKey:
        return Problem("invalid_request", "body")
    except (ValueError, RecursionError):
        return Problem("invalid_request", "body")
    if type(value) is not dict:
        return Problem("invalid_request", "body")
    return value


def _controls(value: str) -> bool:
    return any(unicodedata.category(char) in {"Cc", "Cs"} for char in value)


def _question(value: object, limits: Limits, *, minimum: int) -> str | Problem:
    if type(value) is not str or _controls(value):
        return Problem("invalid_type", "question")
    if len(value) > limits.max_question_chars or len(value.strip()) > limits.max_question_chars:
        return Problem("question_too_long", "question")
    stripped = value.strip()
    if not stripped:
        return Problem("empty_question", "question")
    if len(stripped) < minimum:
        reason = "question_too_short" if minimum > 1 else "invalid_type"
        return Problem(reason, "question")
    return stripped


def parse_pages(data: dict[str, object], limits: Limits) -> PagesBody | Problem:
    if set(data) - {"question"}:
        return Problem("unknown_field", "body")
    if "question" not in data:
        return Problem("invalid_type", "question")
    question = _question(data["question"], limits, minimum=1)
    if isinstance(question, Problem):
        return question
    return PagesBody(question)


def parse_real(data: dict[str, object], limits: Limits) -> RealBody | Problem:
    if set(data) - {"question", "language"}:
        return Problem("unknown_field", "body")
    if "language" not in data:
        return Problem("invalid_type", "language")
    if "question" not in data:
        return Problem("invalid_type", "question")
    question = _question(data["question"], limits, minimum=1)
    if isinstance(question, Problem):
        return question
    language = data["language"]
    if type(language) is not str or _controls(language) or language not in ("en", "pt"):
        return Problem("invalid_type", "language")
    return RealBody(question, language)


def parse_fictional(data: dict[str, object], limits: Limits) -> FictionalBody | Problem:
    allowed = {"question", "lockout_confirmed", "model", "serial"}
    if set(data) - allowed:
        return Problem("unknown_field", "body")
    if "lockout_confirmed" not in data or type(data["lockout_confirmed"]) is not bool:
        return Problem("invalid_lockout_confirmed", "lockout_confirmed")
    if "question" not in data:
        return Problem("invalid_type", "question")
    question = _question(data["question"], limits, minimum=3)
    if isinstance(question, Problem):
        return question
    model: str | None = None
    if "model" in data:
        raw_model = data["model"]
        if (
            type(raw_model) is not str
            or _controls(raw_model)
            or not raw_model.strip()
            or len(raw_model) > limits.max_model_chars
        ):
            return Problem("invalid_type", "model")
        model = raw_model
    serial: int | None = None
    if "serial" in data:
        raw_serial = data["serial"]
        if (
            type(raw_serial) is not int
            or isinstance(raw_serial, bool)
            or not 1 <= raw_serial <= limits.serial_max
        ):
            return Problem("invalid_type", "serial")
        serial = raw_serial
    return FictionalBody(question, data["lockout_confirmed"], model, serial)
