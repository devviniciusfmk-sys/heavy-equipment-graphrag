"""Dedicated single-worker loopback process. No service on import."""

from __future__ import annotations

import os

from fastapi import FastAPI
from uvicorn import Config

from equip.workshop_api.app import build_demo_app
from equip.workshop_api.private_pages import load_search
from equip.workshop_api.process import record_process

LOOPBACK = "127.0.0.1"
DEFAULT_PORT = 41761


def configuration(app: FastAPI) -> Config:

    return Config(
        app,
        host=LOOPBACK,
        port=DEFAULT_PORT,
        workers=1,
        loop="asyncio",
        http="h11",
        ws="none",
        lifespan="off",
        proxy_headers=False,
        access_log=False,
        log_config=None,
        log_level="critical",
        server_header=False,
        backlog=8,
        limit_concurrency=16,
        timeout_keep_alive=2,
        timeout_graceful_shutdown=3,
        h11_max_incomplete_event_size=8192,
    )


def serve() -> None:
    from uvicorn import Server

    mode = os.environ.get("WORKSHOP_MODE", "local")
    if mode not in {"local", "proxy"}:
        raise ValueError("Unknown operation mode")
    trusted = frozenset({LOOPBACK}) if mode == "proxy" else frozenset()
    with record_process():
        app = build_demo_app(index_loader=load_search, trusted_proxies=trusted)
        Server(configuration(app)).run()
