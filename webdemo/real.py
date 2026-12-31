"""Forward only a bounded real-source request to the local, quota-owning worker."""

import asyncio
import ipaddress
import re

import httpx2
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.requests import ClientDisconnect

from webdemo.worker import CLIENT_HEADER

_ENDPOINT = "http://127.0.0.1:41761/v1/real"
_NO_STORE = {"Cache-Control": "no-store"}
_JSON = re.compile(r'application/json(?:\s*;\s*charset\s*=\s*(?:"utf-8"|utf-8))?', re.IGNORECASE)


def _reject(code: int, reason: str) -> JSONResponse:
    details = {"status": "rejected", "reason": reason}
    if code == 400:
        details["field"] = "body"
    return JSONResponse(details, status_code=code, headers=_NO_STORE)


async def real_question(request: Request) -> JSONResponse:
    if request.method != "POST":
        return _reject(405, "method_not_allowed")
    if request.scope["query_string"]:
        return _reject(400, "invalid_request")
    media = request.headers.getlist("content-type")
    if len(media) != 1 or not _JSON.fullmatch(media[0].strip()):
        return _reject(415, "unsupported_media_type")
    if request.client is None or "%" in request.client.host:
        return _reject(503, "source_unavailable")
    try:
        peer = ipaddress.ip_address(request.client.host)
        headers = {"Content-Type": "application/json", CLIENT_HEADER: str(peer)}
        async with asyncio.timeout(3):
            body = bytearray()
            async for part in request.stream():
                if len(body) + len(part) > 2048:
                    return _reject(400, "body_too_large")
                body.extend(part)
            # Keep duplicate keys and Unicode intact for the worker's strict parser.
            async with httpx2.AsyncClient(trust_env=False, follow_redirects=False) as client:
                reply = await client.post(_ENDPOINT, content=bytes(body), headers=headers)
            if reply.status_code in (200, 400, 405, 415, 429, 500, 503) and _JSON.fullmatch(
                reply.headers.get("content-type", "")
            ):
                data = reply.json()
                if isinstance(data, dict):
                    return JSONResponse(data, status_code=reply.status_code, headers=_NO_STORE)
    except (TimeoutError, httpx2.TimeoutException):
        return _reject(503, "deadline_exceeded")
    except (ClientDisconnect, httpx2.HTTPError, ValueError, RecursionError):
        pass
    return _reject(503, "source_unavailable")
