"""Test the process entry and ASGI endpoint without a socket."""

import asyncio
import json
import sys
import unittest
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from starlette.types import Message, Scope

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from equip.workshop_api.app import build_demo_app
from equip.workshop_api.gate import Gate
from equip.workshop_api.identity import visitor_key
from equip.workshop_api.limits import Limits
from equip.workshop_api.loopback import configuration
from equip.workshop_api.process import apply_memory_ceiling

EDGE = frozenset({"127.0.0.1"})
A = (b"x-workshop-client-ip", b"192.0.2.17")
B = (b"x-workshop-client-ip", b"192.0.2.18")
PROBE = b'{"question":"sentinel"}'


async def post(
    app: FastAPI,
    chunks: Sequence[bytes] = (PROBE,),
    headers: Sequence[tuple[bytes, bytes]] = (),
    wait: Callable[[], Awaitable[object]] | None = None,
) -> tuple[int, str | None, int]:
    seen: list[Message] = []
    scope: Scope = {
        "type": "http",
        "method": "POST",
        "path": "/v1/pages",
        "root_path": "",
        "scheme": "http",
        "http_version": "1.1",
        "query_string": b"",
        "client": ("127.0.0.1", 6174),
        "server": ("127.0.0.1", 41761),
        "headers": [(b"content-type", b"application/json"), *headers],
    }
    parts = list(chunks)

    async def receive() -> Message:
        if wait:
            await wait()
        if not parts:
            raise AssertionError("unexpected read")
        return {"type": "http.request", "body": parts.pop(0), "more_body": bool(parts)}

    async def send(msg: Message) -> None:
        seen.append(msg)

    await app(scope, receive, send)
    assert (b"cache-control", b"no-store") in seen[0]["headers"]
    raw = b"".join(m.get("body", b"") for m in seen)
    assert b"sentinel" not in raw
    return seen[0]["status"], json.loads(raw).get("reason"), len(parts)


def build(gate: Gate, trusted: frozenset[str] = frozenset()) -> FastAPI:
    with patch.dict("os.environ", WORKSHOP_EXTRA_ROUTES="1"):
        return build_demo_app(
            index=lambda _: (),
            snapshot=type("Stub", (), {"cards": ()})(),
            gate=gate,
            trusted_proxies=trusted,
        )


class Runtime(unittest.IsolatedAsyncioTestCase):
    def test_local_configuration(self) -> None:
        c = configuration(build(Gate(path=None)))
        self.assertEqual((c.host, c.port, c.workers), ("127.0.0.1", 41761, 1))
        self.assertFalse(c.proxy_headers or c.access_log)
        with (
            patch("resource.getrlimit", side_effect=[(-1, -1), (2**28, 2**28)]),
            patch("resource.setrlimit") as setter,
        ):
            self.assertEqual(apply_memory_ceiling(), 2**28)
            self.assertEqual(setter.call_args.args[1], (2**28, 2**28))

    async def test_body_before_copy(self) -> None:
        app = build(Gate(path=None))
        self.assertEqual(await post(app, (b"X" * 2049, b"skipped")), (400, "body_too_large", 1))
        self.assertEqual(
            await post(app, (b"X",), [(b"content-length", b"2049")]), (400, "body_too_large", 1)
        )
        for n in (2047, 2048, 2049):
            begin = '{"question":"ç"'.encode()
            end = b" " * (n - len(begin) - 1) + b"}"
            pair = await post(app, (begin[:-2], begin[-2:], end))
            self.assertEqual(pair[:2], (200, "no_page") if n <= 2048 else (400, "body_too_large"))

    async def test_deadline_while_reading_and_recovery(self) -> None:
        gate = Gate(limits=Limits(deadline_s=0.1), path=None)
        app = build(gate)
        self.assertEqual(
            (await post(app, wait=lambda: asyncio.sleep(1)))[:2], (503, "deadline_exceeded")
        )
        self.assertEqual(gate._inflight, 0)
        self.assertEqual((await post(app))[:2], (200, "no_page"))

    async def test_two_active_no_queue(self) -> None:
        gate = Gate(path=None)
        app = build(gate)
        release, both = asyncio.Event(), asyncio.Event()
        active: list[bool] = []

        async def wait() -> None:
            active.append(True)
            if len(active) == 2:
                both.set()
            await release.wait()

        tasks = [asyncio.create_task(post(app, wait=wait)) for _ in range(2)]
        await asyncio.wait_for(both.wait(), 1)
        try:
            self.assertEqual(await post(app), (503, "busy", 1))
        finally:
            release.set()
            await asyncio.gather(*tasks)
        self.assertEqual(gate._inflight, 0)

    async def test_direct_headers_ignored(self) -> None:
        gate = Gate(path=None)
        app = build(gate)
        for n in range(41):
            code, reason, _ = await post(
                app, headers=[A if n % 2 else B, (b"x-forwarded-for", f"192.0.2.{n}".encode())]
            )
            self.assertEqual(code, 200 if n < 40 else 429)
        self.assertEqual((reason, len(gate._visitors), gate._total), ("daily_visitor_limit", 1, 40))

    async def test_shared_proxy_last_global_slot(self) -> None:
        gate = Gate(path=None)
        app = build(gate, EDGE)
        for i in range(359):
            self.assertIsNone(gate.charge(f"group-{i // 40}"))
        for n in range(40):
            self.assertEqual((await post(app, headers=[A]))[0], 200)
        for n in range(5):
            self.assertEqual(
                (await post(app, headers=[A, (b"x-forwarded-for", str(n).encode())]))[:2],
                (429, "daily_visitor_limit"),
            )
        self.assertEqual(gate._total, 399)
        self.assertEqual((await post(app, headers=[B]))[0], 200)
        self.assertEqual((await post(app, headers=[A]))[:2], (429, "daily_total_limit"))

    async def test_proxy_identity_required(self) -> None:
        gate = Gate(path=None)
        app = build(gate, EDGE)
        for headers in ([], [A, B], [(A[0], b"not-an-address")], [(b"x-forwarded-for", A[1])]):
            self.assertEqual(await post(app, headers=headers), (503, "source_unavailable", 1))
        self.assertEqual(gate._total, 0)
        self.assertIsNone(visitor_key("192.0.2.9", ["192.0.2.7"], EDGE))
        self.assertEqual(
            visitor_key("127.0.0.1", ["::ffff:192.0.2.17"], EDGE),
            visitor_key("127.0.0.1", ["192.0.2.17"], EDGE),
        )


if __name__ == "__main__":
    unittest.main()
