"""Exercise the release configuration without opening a port."""

import json
import os
import sys
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import FastAPI
from starlette.types import Message, Scope

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from equip.workshop_api import loopback, service
from equip.workshop_api.app import build_demo_app
from equip.workshop_api.gate import Gate

FLAG = "WORKSHOP_EXTRA_ROUTES"
EXTRAS = ("/v1/pages", "/v1/fictional")
MISSING = (404, {"status": "rejected", "reason": "not_found"})


async def request(
    app: FastAPI, path: str, body: dict[str, object] | None = None, method: str = "POST"
) -> tuple[int, dict[str, object]]:
    events: list[Message] = []

    async def receive() -> Message:
        if body is None:
            raise AssertionError("Unexpected body read")
        return {"type": "http.request", "body": json.dumps(body).encode(), "more_body": False}

    async def send(event: Message) -> None:
        events.append(event)

    scope: Scope = {
        "type": "http",
        "method": method,
        "path": path,
        "root_path": "",
        "scheme": "http",
        "http_version": "1.1",
        "query_string": b"",
        "client": ("127.0.0.1", 5000),
        "server": ("127.0.0.1", 41761),
        "headers": [(b"content-type", b"application/json")],
    }
    await app(scope, receive, send)
    assert (b"cache-control", b"no-store") in events[0]["headers"]
    return events[0]["status"], json.loads(events[1]["body"])


class Routes(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.enterContext(patch.dict(os.environ, WORKSHOP_PRIVATE_ROOT="/unused"))
        os.environ.pop(FLAG, None)
        os.environ.pop("WORKSHOP_MODE", None)
        self.gate = Gate(path=None)

    def startup(self, loader: Mock) -> FastAPI:
        with (
            patch.object(loopback, "load_search", loader),
            patch.object(loopback, "record_process", return_value=nullcontext()),
            patch("equip.workshop_api.app.Gate", return_value=self.gate),
            patch("uvicorn.Server") as server,
        ):
            loopback.serve()
            server.return_value.run.assert_called_once_with()
            app = server.call_args.args[0].app
            assert isinstance(app, FastAPI)
            return app

    async def test_default_real_only_no_index_no_charge(self) -> None:
        loader = Mock(side_effect=AssertionError("unexpected index read"))
        app = self.startup(loader)
        self.assertEqual([getattr(r, "path", None) for r in app.routes], ["/v1/real"])
        os.environ[FLAG] = "1"  # A live process keeps its startup setting.
        for path in EXTRAS:
            for method in ("POST", "GET", "OPTIONS"):
                self.assertEqual(await request(app, path, method=method), MISSING)
        self.assertEqual(self.gate._total, 0)
        code, result = await request(
            app,
            "/v1/real",
            {
                "question": "why does my track keep coming off?",
                "language": "en",
            },
        )
        self.assertEqual((code, result["status"], self.gate._total), (200, "answered", 1))
        loader.assert_not_called()

    async def test_closed_before_identity_even_with_injected_index(self) -> None:
        lookup = Mock(side_effect=AssertionError("unexpected index query"))
        for value in ("", "0", "true", "yes", " 1", "2"):
            os.environ[FLAG] = value
            app = build_demo_app(
                gate=self.gate,
                index=lookup,
                load_sources=False,
                trusted_proxies=frozenset({"127.0.0.1"}),
            )
            for path in EXTRAS:
                self.assertEqual(await request(app, path), MISSING)
            self.assertEqual((await request(app, "/v1/real"))[0], 503)
        lookup.assert_not_called()
        self.assertEqual(self.gate._total, 0)

    def test_local_disabled_before_state_and_sources(self) -> None:
        with (
            patch.object(service, "_local_index") as index,
            patch.object(service, "_local_snapshot") as snapshot,
            patch.object(service, "_local_gate") as gate,
        ):
            for path in EXTRAS:
                self.assertEqual(service.local_request(path, b"{}"), MISSING)
            index.assert_not_called()
            snapshot.assert_not_called()
            gate.assert_not_called()

    async def test_explicit_opt_in_loads_once(self) -> None:
        os.environ[FLAG] = "1"
        loader = Mock(return_value=lambda _: ())
        app = self.startup(loader)
        os.environ.pop(FLAG)
        self.assertEqual({getattr(r, "path", None) for r in app.routes}, {"/v1/real", *EXTRAS})
        for _ in range(2):
            code, result = await request(app, EXTRAS[0], {"question": "engine"})
            self.assertEqual((code, result["reason"]), (200, "no_page"))
        code, result = await request(
            app,
            EXTRAS[1],
            {
                "question": "Track tension",
                "lockout_confirmed": False,
            },
        )
        self.assertEqual((code, result["status"]), (200, "refused"))
        loader.assert_called_once_with()
        self.assertEqual(self.gate._total, 3)


if __name__ == "__main__":
    unittest.main()
