"""Read one local demo request from stdin, return one public body."""

from __future__ import annotations

import contextlib
import json
import os
import sys
from pathlib import Path

ROUTES = frozenset(("/v1/real", "/v1/fictional", "/v1/pages"))
MAX_ENVELOPE = 4096
SPACE = " \r\n\t"


def envelope(raw: bytes) -> tuple[str, bytes]:
    """Count all stdin bytes for the wrapper. Only the body token goes to HTTP validation.

    Whitespace inside an object contributes to its byte count. Whitespace before its
    opening brace or after its closing brace belongs to the wrapper.
    """
    if len(raw) > MAX_ENVELOPE:
        raise ValueError
    text = raw.decode("utf-8").strip(SPACE)
    if not text.startswith("{"):
        raise ValueError
    dec = json.JSONDecoder()
    fields = {}
    cursor = 1
    for index in range(2):
        cursor += len(text[cursor:]) - len(text[cursor:].lstrip(SPACE))
        key, cursor = dec.raw_decode(text, cursor)
        if not isinstance(key, str) or key not in ("route", "body") or key in fields:
            raise ValueError
        cursor += len(text[cursor:]) - len(text[cursor:].lstrip(SPACE))
        if text[cursor : cursor + 1] != ":":
            raise ValueError
        cursor += 1
        cursor += len(text[cursor:]) - len(text[cursor:].lstrip(SPACE))
        start = cursor
        value, cursor = dec.raw_decode(text, cursor)
        fields[key] = text[start:cursor].encode("utf-8") if key == "body" else value
        cursor += len(text[cursor:]) - len(text[cursor:].lstrip(SPACE))
        if text[cursor : cursor + 1] != ("," if index == 0 else "}"):
            raise ValueError
        cursor += 1
    route = fields["route"]
    if cursor != len(text) or type(route) is not str or route not in ROUTES:
        raise ValueError
    return route, fields["body"]


def handle(raw: bytes, invoke) -> tuple[int, dict]:
    # A rejected envelope never selects another data source or a caller-provided path.
    try:
        route, body = envelope(raw)
    except (ValueError, RecursionError):
        return 400, {"status": "rejected", "reason": "invalid_request", "field": "body"}
    return invoke(route, body)


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    try:
        with (
            open(os.devnull, "w") as sink,
            contextlib.redirect_stdout(sink),
            contextlib.redirect_stderr(sink),
        ):
            raw = sys.stdin.buffer.read(MAX_ENVELOPE + 1) if len(sys.argv) == 1 else b""
            status, payload = handle(raw, invoke_local)
            output = json.dumps(payload, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    except (
        OSError,
        ValueError,
        RuntimeError,
        LookupError,
        TypeError,
        AttributeError,
        MemoryError,
        ImportError,
    ):
        status = 500
        output = '{"status":"rejected","reason":"internal_error"}'
    sys.stdout.write(output + "\n")
    return 0 if status == 200 else (2 if 400 <= status < 500 else 3)


def invoke_local(route: str, body: bytes) -> tuple[int, dict]:
    from equip.workshop_api.service import local_request

    return local_request(route, body)


if __name__ == "__main__":
    raise SystemExit(main())
