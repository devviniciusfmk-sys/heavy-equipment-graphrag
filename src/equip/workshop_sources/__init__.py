"""Internal G1 adapter. Only the fixed composer decides the answer."""

from dataclasses import dataclass
from html import escape
from typing import Any

from equip.answer import TemplateComposer, refusal
from equip.schemas import Answer, AskRequest, Evidence
from equip.workshop_sources._sources import HAZARDS, catalog, sections

__all__ = ["FixedView", "PanelContext", "compose", "rule_reference", "run", "sections"]


@dataclass(frozen=True, slots=True, kw_only=True)
class PanelContext:
    """Server-only, scoped to one request. Never construct from payload or model output."""

    hazard: str
    value_requested: bool = False
    authorized: bool = False
    language: str = "en"


@dataclass(frozen=True, slots=True)
class FixedView:
    answer: Answer
    panel_html: str


def _panel(request: AskRequest, answer: Answer, context: PanelContext | None) -> str:
    if (
        type(context) is not PanelContext
        or context.authorized is not True
        or context.value_requested is not True
        or type(context.hazard) is not str
        or context.hazard not in HAZARDS
        or type(context.language) is not str
        or context.language not in ("en", "pt")
        or answer.composer != "template"
        or not answer.refused
        or answer.refusal not in ("unsafe_request", "needs_lockout_confirmation")
        or not refusal.asks_for_spec(request.question)
    ):
        return ""
    data = catalog()
    if data is None:
        return ""
    case = next(row for row in data["cases"] if row["hazard"] == context.hazard)
    lang = context.language
    label, link = (
        ("Caso real semelhante", "Relatório final da MSHA")
        if lang == "pt"
        else ("Related real incident", "MSHA final report")
    )
    return (
        f'<aside data-origin="real" lang="{lang}"><strong>{label}</strong> '
        f"<time>{escape(case['date'])}</time><p>{escape(case['summary'][lang])}</p>"
        f'<a rel="noopener noreferrer" href="{escape(case["url"])}">{link}</a> · '
        f"{escape(case['cited_rule'])}</aside>"
    )


def compose(
    request: AskRequest, evidence: Evidence, *, panel: PanelContext | None = None
) -> FixedView:
    """Run v4 once. Keep the original Answer intact, including its measured latency."""
    answer = TemplateComposer().compose(request, evidence)
    return FixedView(answer=answer, panel_html=_panel(request, answer, panel))


def rule_reference(language: str = "en") -> dict[str, str] | None:
    """Independent reference, never appended to a case or answer."""
    if type(language) is not str or language not in ("en", "pt"):
        return None
    data = catalog()
    if data is None:
        return None
    rule = data["standard"]
    return {
        "origin": "real",
        "citation": rule["id"],
        "summary": rule["summary"][language],
        "source": rule["url"],
        "scope_source": rule["scope_url"],
    }


def run(payload: dict[str, Any], *, offline: bool, chat: object) -> dict[str, Any]:
    """Internal local lookup by exact ID only. No provider, panel or public search."""
    if (
        type(payload) is not dict
        or payload.keys() != {"section_id"}
        or type(payload["section_id"]) is not str
        or type(offline) is not bool
        or chat is not None
    ):
        raise ValueError("Invalid G1 request")
    for row in sections():
        if row["section_id"] == payload["section_id"]:
            return {"secoes": [row]}
    raise ValueError("Invalid G1 request")
