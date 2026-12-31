"""Public path object for real and fictional HTTP 200 responses."""

from __future__ import annotations

from equip.workshop_api.cards import card_links

CFR_REPAIR = "https://www.ecfr.gov/current/title-30/section-56.14105"
REPAIR_RULE = "repair_lockout"
REPAIR_NOTICE = {
    "en": (
        "30 CFR 56.14105 requires power off and machinery blocked against hazardous motion "
        "before repairs or maintenance. Movement or activation is allowed only as needed for "
        "adjustments or tests that require it, with people effectively protected from hazardous "
        "motion. " + CFR_REPAIR
    ),
    "pt": (
        "A 30 CFR 56.14105 exige energia desligada e máquina bloqueada contra movimentos "
        "perigosos antes de reparos ou manutenção. Movimento ou acionamento só é permitido "
        "na medida indispensável a ajustes ou testes que o exijam, com proteção eficaz das "
        "pessoas contra movimentos perigosos. " + CFR_REPAIR
    ),
}


def empty_path() -> dict[str, object]:
    """Unread stages stay null or empty. Nothing here is inferred."""
    return {
        "machine": {"model": None, "serial": None},
        "sections": [],
        "edges": [],
        "safety": [],
        "sources": [],
    }


def with_real_path(payload: dict[str, object], model: str | None = None) -> dict[str, object]:
    """Copy card ids, titles and links that the real answer already returned."""
    path = empty_path()
    sections: list[dict[str, object]] = []
    sources: list[dict[str, object]] = []
    edges = []
    pt = payload.get("language") == "pt"
    items = payload.get("items")
    if isinstance(items, list):
        for item in items:
            if type(item) is not dict:
                continue
            section_id = item.get("section_id")
            title = item.get("title")
            if type(section_id) is str and type(title) is str:
                sections.append({"id": section_id, "title": title})
                if model:
                    edges.append(
                        {
                            "source": model,
                            "relation": "SECTION",
                            "target": title,
                            "section": section_id,
                        }
                    )
                page = ("Página " if pt else "Page ") + item["page"]
                edges.append(
                    {"source": title, "relation": "ON_PAGE", "target": page, "section": section_id}
                )
                if "text" in item:
                    for relation, label in card_links(section_id, pt):
                        edges.append(
                            {
                                "source": title,
                                "relation": relation,
                                "target": label,
                                "section": section_id,
                            }
                        )
            elif item.get("kind") == "case":
                report = "MSHA " + item["date"]
                edges.append(
                    {
                        "source": report,
                        "relation": "CITES",
                        "target": item["cited_rule"],
                        "section": report,
                    }
                )
            link = item.get("link")
            if type(link) is str:
                page = item.get("page")
                sources.append(
                    {
                        "page": page if item.get("kind") == "card" and type(page) is str else None,
                        "link": link,
                    }
                )
    if sections:
        path["machine"] = {"model": model, "serial": None}
    reason = payload.get("reason")
    safety: list[dict[str, str]] = []
    if reason == "torque_without_value":
        safety.append({"rule": "no_torque_value", "reason": reason})
    if reason and any(edge["relation"] == "CITES" for edge in edges):
        safety.append({"rule": "source_selection", "reason": "unsafe_request"})
    elif isinstance(reason, str) and reason != "torque_without_value":
        safety.append({"rule": "source_selection", "reason": reason})
    if sections:
        notice = REPAIR_NOTICE["pt" if pt else "en"]
        safety.append({"rule": REPAIR_RULE, "reason": notice})
        sources.append({"page": None, "link": CFR_REPAIR})
    path["safety"] = safety
    path["edges"] = edges
    path["sections"] = sections
    path["sources"] = sources
    out = dict(payload)
    out["path"] = path
    return out
