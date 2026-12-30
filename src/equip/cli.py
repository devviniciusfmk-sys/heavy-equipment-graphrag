"""Terminal client for the same authenticated API used by other callers."""

import os
from typing import Annotated
from uuid import UUID

import httpx2
import typer
from pydantic import ValidationError

from equip.schemas import Answer, AskRequest, Machine, Mode

app = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False)


def client() -> httpx2.Client:
    token = os.getenv("EQUIP_TOKEN")
    if not token:
        raise typer.BadParameter("Set EQUIP_TOKEN for the service.")
    return httpx2.Client(
        base_url=os.getenv("EQUIP_API_URL", "http://127.0.0.1:8000"),
        headers={"Authorization": f"Bearer {token}"},
        timeout=15,
        trust_env=False,
    )


def checked_request(method: str, path: str, payload: AskRequest | None = None) -> httpx2.Response:
    try:
        with client() as api:
            response = api.request(method, path, json=payload.model_dump() if payload else None)
            response.raise_for_status()
            return response
    except httpx2.HTTPStatusError as exc:
        typer.echo(f"Service returned HTTP {exc.response.status_code}.", err=True)
    except httpx2.RequestError:
        typer.echo("Could not reach the service.", err=True)
    raise typer.Exit(1)


@app.command()
def ask(
    question: str,
    model: Annotated[str | None, typer.Option()] = None,
    serial: Annotated[int | None, typer.Option(min=1, max=2147483647)] = None,
    mode: Annotated[Mode, typer.Option()] = "hybrid",
    lockout_confirmed: Annotated[bool, typer.Option("--lockout-confirmed/--no-lockout-confirmed")] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    try:
        query = AskRequest(
            question=question,
            machine=Machine(model=model, serial=serial),
            mode=mode,
            lockout_confirmed=lockout_confirmed,
        )
    except ValidationError:
        raise typer.BadParameter("Question must contain 3 to 500 characters.") from None
    response = checked_request("POST", "/v1/ask", query)
    try:
        answer = Answer.model_validate_json(response.content)
    except ValidationError:
        typer.echo("Invalid answer from the service.", err=True)
        raise typer.Exit(1) from None
    if as_json:
        typer.echo(answer.model_dump_json())
        return
    for warning in answer.safety:
        typer.echo(warning if warning.startswith("Safety:") else f"Safety: {warning}")
    typer.echo(answer.text)
    if answer.refusal:
        typer.echo(f"Refusal: {answer.refusal}")
    if answer.confidence:
        typer.echo(f"Confidence: {answer.confidence}")
    for reason in answer.confidence_reasons:
        typer.echo(f"  {reason}")
    for citation in answer.citations:
        typer.echo(f"Source: {citation.section_id} | {citation.quote}")
    for path in answer.paths:
        for step in path.steps:
            typer.echo(f"{step.src} --{step.rel}--> {step.dst} [{step.section_id}]")


@app.command("training-card")
def training_card(report: UUID) -> None:
    response = checked_request("GET", f"/v1/field-reports/{report}/training-card")
    typer.echo(response.text, nl=False)
