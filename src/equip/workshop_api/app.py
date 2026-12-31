"""One HTTP application for in-process tests and local operation."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.requests import ClientDisconnect

from equip.workshop_api.catalog import Snapshot, load_snapshot
from equip.workshop_api.gate import Gate
from equip.workshop_api.identity import visitor_key
from equip.workshop_api.limits import DEFAULT_LIMITS, Limits
from equip.workshop_api.service import Index, _error, dispatch, enabled_routes

_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE", "CONNECT")


def _response(pair: tuple[int, dict[str, object]]) -> JSONResponse:
    status, payload = pair
    return JSONResponse(
        status_code=status,
        content=payload,
        headers={"Cache-Control": "no-store", "Connection": "close"},
    )


async def _read(request: Request, limit: int) -> tuple[bytes, str | None]:
    sizes = request.headers.getlist("content-length")
    if sizes:
        value = sizes[0]
        if (
            len(sizes) != 1
            or request.headers.getlist("transfer-encoding")
            or not value.isascii()
            or not value.isdecimal()
            or len(value) > 18
        ):
            return b"", "invalid_request"
        if int(value) > limit:
            return b"", "body_too_large"
    received = bytearray()
    async for chunk in request.stream():
        if len(chunk) > limit - len(received):
            return b"", "body_too_large"
        received.extend(chunk)
    if sizes and len(received) != int(sizes[0]):
        return b"", "invalid_request"
    return bytes(received), None


def build_demo_app(
    *,
    snapshot: Snapshot | None = None,
    load_sources: bool = True,
    index: Index | None = None,
    index_loader: Callable[[], Index | None] | None = None,
    gate: Gate | None = None,
    trusted_proxies: frozenset[str] = frozenset(),
    limits: Limits | None = None,
) -> FastAPI:
    caps = limits or (gate.limits if gate is not None else DEFAULT_LIMITS)
    gate = gate or Gate(caps)
    routes = enabled_routes()
    if "/v1/pages" in routes and index_loader is not None:
        index = index_loader()
    if snapshot is None and load_sources:
        try:
            snapshot = load_snapshot()
        except (
            OSError,
            ValueError,
            TypeError,
            LookupError,
            ImportError,
            RuntimeError,
            MemoryError,
            ClientDisconnect,
        ):
            snapshot = None
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)

    @app.exception_handler(404)
    async def not_found(request: Request, exc: Exception) -> JSONResponse:
        return _response(_error("not_found"))

    async def handle(request: Request) -> JSONResponse:
        ticket = None
        delegated = False
        try:
            peer = request.client.host if request.client else ""
            visitor = visitor_key(
                peer, request.headers.getlist("x-workshop-client-ip"), trusted_proxies
            )
            if visitor is None:
                return _response(_error("source_unavailable"))
            ticket = gate.try_acquire()
            if ticket.error:
                return _response(_error(ticket.error))
            # Storage may block. Never hold the event loop or release a busy
            # slot on cancellation. The quota lock is separate from the slots.
            debit = asyncio.create_task(asyncio.to_thread(gate.charge, visitor))
            try:
                async with asyncio.timeout(ticket.budget()):
                    reason = await asyncio.shield(debit)
            except (TimeoutError, asyncio.CancelledError):
                delegated = True

                held = ticket

                def finish(task: asyncio.Task[str | None]) -> None:
                    held.release()
                    if not task.cancelled():
                        task.exception()

                debit.add_done_callback(finish)
                raise
            except (
                OSError,
                ValueError,
                TypeError,
                LookupError,
                ImportError,
                RuntimeError,
                MemoryError,
                ClientDisconnect,
            ):
                return _response(_error("source_unavailable"))
            if ticket.budget() <= 0:
                return _response(_error("deadline_exceeded"))
            if reason:
                return _response(_error(reason))
            if request.method != "POST":
                return _response(_error("method_not_allowed"))
            if request.scope.get("query_string"):
                return _response(_error("invalid_request"))
            media = request.headers.getlist("content-type")
            if len(media) != 1:
                return _response(_error("unsupported_media_type"))
            async with asyncio.timeout(ticket.budget()):
                raw, problem = await _read(request, caps.max_body_bytes)
            if problem:
                return _response(_error(problem))
            if ticket.budget() <= 0:
                return _response(_error("deadline_exceeded"))
            # A caller timing out must not free a slot still occupied by a worker.
            future = asyncio.create_task(
                asyncio.to_thread(
                    dispatch,
                    method=request.method,
                    route=request.scope["path"],
                    media=media[0],
                    body=raw,
                    visitor=visitor,
                    query="",
                    gate=gate,
                    limits=caps,
                    snapshot=snapshot,
                    index=index,
                    admitted=ticket,
                    routes=routes,
                )
            )
            delegated = True
            async with asyncio.timeout(ticket.budget()):
                answer = await asyncio.shield(future)
            return _response(answer)
        except TimeoutError:
            return _response(_error("deadline_exceeded"))
        except (
            OSError,
            ValueError,
            TypeError,
            LookupError,
            ImportError,
            RuntimeError,
            MemoryError,
            ClientDisconnect,
        ):
            return _response(_error("internal_error"))
        finally:
            if ticket is not None and not delegated:
                ticket.release()

    for path in routes:
        app.add_api_route(path, handle, methods=list(_METHODS))
    return app
