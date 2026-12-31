"""Requests per minute by client address, for /v1/ only. Kept in memory, never written anywhere."""

import math
import time
from collections import OrderedDict, deque
from collections.abc import Callable

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

WINDOW = 60.0
# Past this many addresses, the one unseen for longest is forgotten.
MAX_CLIENTS = 10_000


class RateLimit:
    def __init__(
        self, app: ASGIApp, limit: int, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.app, self.limit, self.clock = app, limit, clock
        self.clients: OrderedDict[str, deque[float]] = OrderedDict()

    def wait(self, client: str) -> int:
        """Seconds until this client may ask again; 0 counts the request and lets it pass."""
        now = self.clock()
        hits = self.clients.setdefault(client, deque())
        self.clients.move_to_end(client)
        if len(self.clients) > MAX_CLIENTS:
            self.clients.popitem(last=False)
        while hits and now - hits[0] >= WINDOW:
            hits.popleft()
        if len(hits) >= self.limit:
            return math.ceil(WINDOW - (now - hits[0]))
        hits.append(now)
        return 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # With uvicorn --root-path the path arrives with the prefix in front.
        path = scope.get("path", "").removeprefix(scope.get("root_path", ""))
        if scope["type"] == "http" and path.startswith("/v1/"):
            # The server sets this: uvicorn takes X-Forwarded-For from 127.0.0.1 only.
            client = scope.get("client")
            wait = self.wait(client[0] if client else "")
            if wait:
                response = JSONResponse(
                    {"detail": "Too many requests"}, 429, {"retry-after": str(wait)}
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
