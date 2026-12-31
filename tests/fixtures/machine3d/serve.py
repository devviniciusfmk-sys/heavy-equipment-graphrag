"""TEST DATA server: the demo app, with marked test answers that carry `facts`.

Run inside repo/:  python tests/fixtures/machine3d/serve.py 8105
"""

import json
import sys
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from webdemo.server import create_demo_app

ANSWERS = json.loads((Path(__file__).parent / "answers.json").read_text("utf-8"))


def create_test_app() -> FastAPI:
    app = create_demo_app(rate_limit=0)

    @app.middleware("http")
    async def test_answers(request: Request, call_next: Any) -> Any:
        if request.method == "POST" and request.url.path == "/v1/ask":
            body = await request.json()
            key = f"{str(body.get('question_id')).removeprefix('part-')}|{(body.get('machine') or {}).get('serial')}"
            if key in ANSWERS:
                return JSONResponse(ANSWERS[key])
        return await call_next(request)

    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(create_test_app(), host="127.0.0.1", port=int(sys.argv[1]))
