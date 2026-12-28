import hashlib
import secrets
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from equip import cli
from equip.api import create_app
from equip.api.repository import AlreadyReviewed, Identity, Section
from equip.api.standalone import EmptyRetriever
from equip.feedback import Decision, Receipt, Submission, TrainingCard
from equip.schemas import Answer, AskRequest, Citation, Evidence


class MemoryRepository:
    def __init__(self) -> None:
        self.tokens: dict[str, Identity] = {}
        self.tiers = {
            "guide#intro": "public",
            "guide#dealer": "dealer",
            "guide#private": "internal",
        }
        self.receipts: dict[UUID, Receipt] = {}
        self.reports: dict[UUID, Submission] = {}
        self.ready = True

    def issue(self, role: str) -> dict[str, str]:
        token = secrets.token_urlsafe(32)
        self.tokens[hashlib.sha256(token.encode()).hexdigest()] = Identity.model_validate(
            {"id": uuid4(), "role": role}
        )
        return {"Authorization": f"Bearer {token}"}

    def ping(self) -> bool:
        return self.ready

    def authenticate(self, digest: str) -> Identity | None:
        return self.tokens.get(digest)

    def section(self, section_id: str, access: list[str]) -> Section | None:
        if self.tiers.get(section_id) not in access:
            return None
        return Section(id=section_id, document_id="guide", heading="Fixture", body="Fixture body")

    def submit(self, report: Submission) -> Receipt:
        receipt = Receipt(id=uuid4(), status="pending", reviewed_by=None, reviewed_at=None)
        self.reports[receipt.id] = report
        self.receipts[receipt.id] = receipt
        return receipt

    def review(self, report_id: UUID, status: Decision, reviewer: UUID) -> Receipt | None:
        receipt = self.receipts.get(report_id)
        if receipt is None:
            return None
        if receipt.status != "pending":
            raise AlreadyReviewed
        receipt = Receipt(
            id=report_id, status=status, reviewed_by=str(reviewer), reviewed_at=datetime.now(UTC)
        )
        self.receipts[report_id] = receipt
        return receipt

    def card(self, report_id: UUID, access: list[str]) -> TrainingCard | None:
        receipt = self.receipts.get(report_id)
        if receipt is None or receipt.status != "verified" or not self.reports[report_id].fixed:
            return None
        return TrainingCard.model_validate(
            {**self.reports[report_id].model_dump(), "id": report_id, "sources": ["guide#intro"]}
        )


class RecordingRetriever(EmptyRetriever):
    def __init__(self) -> None:
        self.calls: list[tuple[AskRequest, list[str]]] = []

    def retrieve(self, request: AskRequest, access: list[str]) -> Evidence:
        self.calls.append((request, access))
        return super().retrieve(request, access)


class FixtureComposer:
    def compose(self, request: AskRequest, evidence: Evidence) -> Answer:
        assert request.machine == evidence.machine
        if request.machine.serial is None:
            return Answer(
                status="refused",
                text="Which serial?",
                refusal="missing_serial",
                composer="template",
                latency_ms=0,
            )
        return Answer(
            status="answered",
            text="Fixture answer",
            safety=["Fixture warning"],
            citations=[Citation(section_id="guide#intro", quote="Fixture body")],
            confidence="low",
            composer="template",
            latency_ms=0,
        )


class Service:
    def __init__(self) -> None:
        self.repo = MemoryRepository()
        self.retriever = RecordingRetriever()
        self.app = create_app(self.repo, self.retriever, FixtureComposer())
        self.http = TestClient(self.app)
        self.tech = self.repo.issue("technician")
        self.reviewer = self.repo.issue("reviewer")


@pytest.fixture
def service() -> Service:
    return Service()


def submission() -> dict[str, object]:
    return {
        "model": "PX-210",
        "serial": 5200,
        "symptom_id": "symptom:slow-swing",
        "cause_id": "cause:worn-swing-seal",
        "procedure_id": "procedure:replace-swing-seal",
        "fixed": True,
        "note": "Field observation only.",
    }


def test_readiness(service: Service) -> None:
    assert service.http.get("/health").json() == {"api": "ok", "database": "ok"}
    service.repo.ready = False
    response = service.http.get("/health")
    assert response.status_code == 503 and response.json()["database"] == "unavailable"


@pytest.mark.parametrize(
    "role,tiers",
    [("technician", ["public", "dealer"]), ("reviewer", ["public", "dealer", "internal"])],
)
def test_ask_uses_authenticated_scope(service: Service, role: str, tiers: list[str]) -> None:
    query = {
        "question": "Which source?",
        "machine": {"model": "PX-210", "serial": 5200},
        "mode": "graph",
    }
    response = service.http.post("/v1/ask", json=query, headers=service.repo.issue(role))
    assert response.status_code == 200
    assert response.json()["citations"][0]["section_id"] == "guide#intro"
    assert service.retriever.calls == [(AskRequest.model_validate(query), tiers)]


def test_token_required_and_revocation(service: Service) -> None:
    query = {"question": "Which source?"}
    for headers in [{}, service.tech]:
        service.repo.tokens.clear()
        response = service.http.post("/v1/ask", json=query, headers=headers)
        assert response.status_code == 401 and response.headers["WWW-Authenticate"] == "Bearer"
    assert service.retriever.calls == []


def test_sections_include_encoded_fragments(service: Service) -> None:
    for section in ["intro", "dealer"]:
        assert (
            service.http.get(f"/v1/sections/guide%23{section}", headers=service.tech).status_code
            == 200
        )
    hidden = service.http.get("/v1/sections/guide%23private", headers=service.tech)
    missing = service.http.get("/v1/sections/missing", headers=service.tech)
    assert hidden.status_code == missing.status_code == 404 and hidden.json() == missing.json()
    assert (
        service.http.get("/v1/sections/guide%23private", headers=service.reviewer).status_code
        == 200
    )


@pytest.mark.parametrize("decision", ["verified", "rejected"])
def test_field_report_lifecycle(service: Service, decision: str) -> None:
    report = service.http.post("/v1/field-reports", json=submission(), headers=service.tech)
    assert report.status_code == 201 and report.json()["status"] == "pending"
    assert report.json()["reviewed_by"] is None and report.json()["reviewed_at"] is None
    path = "/v1/field-reports/" + report.json()["id"]
    assert service.http.get(path + "/training-card", headers=service.tech).status_code == 404
    params = {"status": decision}
    assert service.http.post(path + "/review", json=params, headers=service.tech).status_code == 403
    reviewed = service.http.post(path + "/review", json=params, headers=service.reviewer)
    assert reviewed.status_code == 200 and reviewed.json()["status"] == decision
    reviewer_id = next(user.id for user in service.repo.tokens.values() if user.role == "reviewer")
    assert reviewed.json()["reviewed_by"] == str(reviewer_id)
    assert datetime.fromisoformat(reviewed.json()["reviewed_at"]).tzinfo is not None
    assert (
        service.http.post(path + "/review", json=params, headers=service.reviewer).status_code
        == 409
    )
    assert service.http.get(path + "/training-card", headers=service.tech).status_code == (
        200 if decision == "verified" else 404
    )


def test_submission_and_review_validation(service: Service) -> None:
    overrides: list[dict[str, object]] = [
        {"status": "verified"},
        {"serial": 0},
        {"note": "a" * 1001},
    ]
    for extras in overrides:
        response = service.http.post(
            "/v1/field-reports", json=submission() | extras, headers=service.tech
        )
        assert response.status_code == 422
    assert not service.repo.receipts
    path = f"/v1/field-reports/{uuid4()}/review"
    assert (
        service.http.post(path, json={"status": "verified"}, headers=service.reviewer).status_code
        == 404
    )
    assert (
        service.http.post(path, json={"status": "pending"}, headers=service.reviewer).status_code
        == 422
    )


def test_cli_ask_and_training_card(service: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "client", lambda: TestClient(service.app, headers=service.tech))
    runner = CliRunner()
    args = ["ask", "Which source?", "--model", "PX-210", "--serial", "5200", "--mode", "text"]
    result = runner.invoke(cli.app, [*args, "--json"])
    assert result.exit_code == 0, result.output
    assert Answer.model_validate_json(result.output).status == "answered"
    assert service.retriever.calls[-1][0].mode == "text"
    display = runner.invoke(cli.app, args)
    assert display.exit_code == 0
    assert display.output.index("Fixture warning") < display.output.index("Fixture answer")
    assert "guide#intro" in display.output
    missing = runner.invoke(cli.app, ["ask", "Which source?"])
    assert missing.exit_code == 0 and "missing_serial" in missing.output
    receipt = service.repo.submit(Submission.model_validate(submission()))
    command = ["training-card", str(receipt.id)]
    assert runner.invoke(cli.app, command).exit_code != 0
    service.repo.review(receipt.id, "verified", uuid4())
    card = runner.invoke(cli.app, command)
    assert card.exit_code == 0 and "guide#intro" in card.output
    assert "Field observation" not in card.output
