"""HTTP interface. Integration supplies the contract's retriever and composer."""

import hashlib
import math
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from equip.api.repository import AlreadyReviewed, Identity, InvalidReference, Repository, Section
from equip.feedback import Receipt, Review, Submission
from equip.schemas import Answer, AskRequest, Composer, Retriever


def _json_safe(value: object) -> object:
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(item) for item in value]
    return value


def create_app(repo: Repository, retriever: Retriever, composer: Composer) -> FastAPI:
    app = FastAPI(title="Pampa Ironworks service manuals")
    bearer = HTTPBearer(auto_error=False)

    def identity(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> Identity:
        if credentials is not None:
            digest = hashlib.sha256(credentials.credentials.encode()).hexdigest()
            user = repo.authenticate(digest)
            if user is not None:
                return user
        raise HTTPException(
            401, "Valid bearer token required", headers={"WWW-Authenticate": "Bearer"}
        )

    user_dep = Depends(identity)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        detail = jsonable_encoder(_json_safe(exc.errors()))
        return JSONResponse({"detail": detail}, status_code=422)

    @app.exception_handler(psycopg.OperationalError)
    async def database_unavailable(request: Request, exc: psycopg.OperationalError) -> JSONResponse:
        return JSONResponse({"detail": "Database unavailable"}, status_code=503)

    @app.get("/health")
    def health() -> JSONResponse:
        try:
            ready = repo.ping()
        except psycopg.OperationalError:
            ready = False
        return JSONResponse(
            {"api": "ok", "database": "ok" if ready else "unavailable"},
            status_code=200 if ready else 503,
        )

    @app.post("/v1/ask")
    def ask(query: AskRequest, user: Annotated[Identity, user_dep]) -> Answer:
        evidence = retriever.retrieve(query, user.access)
        return composer.compose(query, evidence)

    @app.get("/v1/sections/{id}")
    def section(id: str, user: Annotated[Identity, user_dep]) -> Section:
        source = repo.section(id, user.access)
        if source is None:
            raise HTTPException(404, "Section not found")
        return source

    @app.post("/v1/field-reports", status_code=201)
    def submit(report: Submission, user: Annotated[Identity, user_dep]) -> Receipt:
        try:
            return repo.submit(report)
        except InvalidReference:
            raise HTTPException(422, "Invalid symptom, cause or procedure") from None

    @app.post("/v1/field-reports/{id}/review")
    def review(id: UUID, decision: Review, user: Annotated[Identity, user_dep]) -> Receipt:
        if user.role != "reviewer":
            raise HTTPException(403, "Reviewer role required")
        try:
            receipt = repo.review(id, decision.status, user.id)
        except AlreadyReviewed:
            raise HTTPException(409, "Report already reviewed") from None
        if receipt is None:
            raise HTTPException(404, "Report not found")
        return receipt

    @app.get("/v1/field-reports/{id}/training-card", response_class=PlainTextResponse)
    def training_card(id: UUID, user: Annotated[Identity, user_dep]) -> PlainTextResponse:
        card = repo.card(id, user.access)
        if card is None:
            raise HTTPException(404, "Training card not found")
        return PlainTextResponse(card.markdown(), media_type="text/markdown")

    return app
