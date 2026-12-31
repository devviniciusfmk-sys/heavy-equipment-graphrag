"""One POST path for the HTTP app and for scripts/workshop_request.py. This module does not listen."""

from __future__ import annotations

import os
from collections.abc import Callable
from functools import lru_cache

from equip.workshop_api.body import (
    FictionalBody,
    PagesBody,
    Problem,
    RealBody,
    parse_fictional,
    parse_pages,
    parse_real,
    read_object,
)
from equip.workshop_api.catalog import Snapshot, load_snapshot
from equip.workshop_api.gate import Admission, Gate
from equip.workshop_api.limits import DEFAULT_LIMITS, Limits
from equip.workshop_api.pages import answer_pages, rejects_enumeration
from equip.workshop_api.private_pages import load_search
from equip.workshop_api.projection import empty_path, with_real_path
from equip.workshop_api.real import answer_real
from equip.workshop_api.state import state_dir

Index = Callable[[str], tuple[tuple[int, str | None], ...] | None]
LOCAL_VISITOR = "local"
_PUBLIC = ("/v1/real",)
_ROUTES = _PUBLIC + ("/v1/pages", "/v1/fictional")
_HTTP = {
    "invalid_type": 400,
    "unknown_field": 400,
    "empty_question": 400,
    "question_too_long": 400,
    "question_too_short": 400,
    "body_too_large": 400,
    "invalid_lockout_confirmed": 400,
    "invalid_request": 400,
    "not_found": 404,
    "method_not_allowed": 405,
    "unsupported_media_type": 415,
    "daily_visitor_limit": 429,
    "daily_total_limit": 429,
    "busy": 503,
    "deadline_exceeded": 503,
    "source_unavailable": 503,
    "internal_error": 500,
}
_FIELDS = frozenset({"question", "language", "model", "serial", "lockout_confirmed", "body"})
_gate: Gate | None = None
_snapshot: Snapshot | None | bool = None


def enabled_routes() -> tuple[str, ...]:
    """Read once at server startup or for a standalone local invocation."""
    return _ROUTES if os.environ.get("WORKSHOP_EXTRA_ROUTES") == "1" else _PUBLIC


def _error(reason: str, field: str | None = None) -> tuple[int, dict[str, object]]:
    body: dict[str, object] = {"status": "rejected", "reason": reason}
    code = _HTTP[reason]
    if code == 400:
        chosen = field if field in _FIELDS else "body"
        body["field"] = chosen
    return code, body


def _media_ok(value: str | None) -> bool:
    if not value:
        return False
    parts = [part.strip() for part in value.split(";")]
    if parts[0].lower() != "application/json":
        return False
    for part in parts[1:]:
        if "=" not in part:
            continue
        name, raw = part.split("=", 1)
        if name.strip().lower() == "charset" and raw.strip().strip('"').lower() != "utf-8":
            return False
    return True


def _fictional(data: dict[str, object]) -> dict[str, object] | str:
    """Return only approved fields for free questions."""
    try:
        from equip.workshop_api.fiction_safe import answer_fictional
    except ImportError:
        return "source_unavailable"
    try:
        result = answer_fictional(data)
    except (
        OSError,
        ValueError,
        RuntimeError,
        LookupError,
        TypeError,
        AttributeError,
        MemoryError,
        ArithmeticError,
        ImportError,
    ):
        return "source_unavailable"
    if type(result) is not dict or type(result.get("status")) is not str:
        return "source_unavailable"
    out = dict(result)
    if type(out.get("path")) is not dict:
        out["path"] = empty_path()
    return out


def dispatch(
    *,
    method: str,
    route: str,
    media: str | None,
    body: bytes,
    visitor: str,
    query: str,
    gate: Gate,
    limits: Limits,
    snapshot: Snapshot | None,
    index: Index | None,
    body_error: str | None = None,
    admitted: Admission | None = None,
    routes: tuple[str, ...] | None = None,
) -> tuple[int, dict[str, object]]:
    """Admit, validate, then run one route. Errors do not contain the question."""
    path, sep, embedded = route.partition("?")
    active = enabled_routes() if routes is None else routes
    if path in _ROUTES and path not in active:
        if admitted is not None:
            admitted.release()
        return _error("not_found")
    if sep:
        query = embedded or query or "1"
    ticket = admitted or gate.admit(visitor)
    if ticket.error is not None:
        return _error(ticket.error)
    try:
        if method != "POST":
            return _error("method_not_allowed")
        if path not in _ROUTES or query:
            return _error("invalid_request", "body")
        if body_error == "body_too_large" or len(body) > limits.max_body_bytes:
            return _error("body_too_large", "body")
        if not _media_ok(media):
            return _error("unsupported_media_type")
        data = read_object(body)
        if isinstance(data, Problem):
            return _error(data.reason, data.field)
        parsed: PagesBody | RealBody | FictionalBody | Problem
        if path == "/v1/pages":
            parsed = parse_pages(data, limits)
        elif path == "/v1/real":
            parsed = parse_real(data, limits)
        else:
            parsed = parse_fictional(data, limits)
        if isinstance(parsed, Problem):
            return _error(parsed.reason, parsed.field)
        if rejects_enumeration(parsed.question):
            return _error("invalid_request", "question")

        def work() -> object:
            if isinstance(parsed, PagesBody):
                if snapshot is None or index is None:
                    return ("err", "source_unavailable")
                found = index(parsed.question)
                if found is None:
                    return ("err", "source_unavailable")
                return answer_pages(snapshot, found, limits)
            if isinstance(parsed, RealBody):
                if snapshot is None:
                    return ("err", "source_unavailable")
                return with_real_path(
                    answer_real(parsed.question, parsed.language, snapshot), snapshot.model
                )
            payload: dict[str, object] = {
                "question": parsed.question,
                "lockout_confirmed": parsed.lockout_confirmed,
            }
            if parsed.model is not None:
                payload["model"] = parsed.model
            if parsed.serial is not None:
                payload["serial"] = parsed.serial
            return _fictional(payload)

        try:
            result = gate.run(ticket, work)
        except (
            OSError,
            ValueError,
            RuntimeError,
            LookupError,
            TypeError,
            AttributeError,
            MemoryError,
            ArithmeticError,
            ImportError,
        ):
            return _error("internal_error")
        if result == "source_unavailable":
            return _error("source_unavailable")
        if result == "deadline_exceeded":
            return _error("deadline_exceeded")
        if isinstance(result, tuple) and len(result) == 2 and result[0] == "err":
            reason = str(result[1])
            if reason not in _HTTP:
                return _error("internal_error")
            return _error(reason)
        if isinstance(result, dict):
            return 200, result
        return _error("internal_error")
    finally:
        ticket.release()


def _local_gate() -> Gate:
    global _gate
    if _gate is None:
        _gate = Gate(DEFAULT_LIMITS, path=state_dir() / "local-quota.json")
    return _gate


def _local_snapshot() -> Snapshot | None:
    global _snapshot
    if _snapshot is False:
        return None
    if _snapshot is None:
        try:
            _snapshot = load_snapshot()
        except (OSError, ValueError, KeyError, TypeError):
            _snapshot = False
            return None
    return _snapshot if isinstance(_snapshot, Snapshot) else None


@lru_cache(maxsize=1)
def _local_index() -> Index | None:
    return load_search()


def local_request(route: str, body: bytes) -> tuple[int, dict[str, object]]:
    """POST application/json as the fixed local visitor. No external identity."""
    if type(route) is not str or type(body) is not bytes:
        return _error("invalid_request", "body")
    routes = enabled_routes()
    if route in _ROUTES and route not in routes:
        return _error("not_found")
    try:
        local_gate = _local_gate()
    except OSError:
        return _error("source_unavailable")
    return dispatch(
        method="POST",
        route=route,
        media="application/json",
        body=body,
        visitor=LOCAL_VISITOR,
        query="",
        gate=local_gate,
        routes=routes,
        limits=DEFAULT_LIMITS,
        snapshot=None if route == "/v1/fictional" else _local_snapshot(),
        index=_local_index() if route == "/v1/pages" else None,
    )
