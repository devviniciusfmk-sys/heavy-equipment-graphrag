"""The suite asks far more than one visitor would, so the demo's rate limit is off in it."""

import webdemo.server

# The module's own app is already built, with the real limit; test_web_demo_public.py uses it.
webdemo.server.RATE_LIMIT = 0
