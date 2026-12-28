"""Negative control for exercising the evaluation pipeline without a database."""
from equip.schemas import Answer, AskRequest, Evidence


class EmptyRetriever:
    def retrieve(self, request: AskRequest, access: list[str]) -> Evidence:
        return Evidence(route="lookup", machine=request.machine, sections=[], paths=[],
                        facts=[], truncated=False)


class RefusingComposer:
    def compose(self, request: AskRequest, evidence: Evidence) -> Answer:
        return Answer(status="refused", text="No supporting section was returned.",
                      refusal="no_evidence", composer="template", latency_ms=0)
