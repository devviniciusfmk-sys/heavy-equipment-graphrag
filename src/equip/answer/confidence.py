"""Confidence by a visible rule, never a probability.

high:   complete graph path + every stated section also found by text search
        + at least one verified repair (Evidence.verified_repairs > 0) for a cause on the path.
medium: complete graph path, without a verified repair or without text confirmation.
low:    text only or an incomplete path. Must not state a torque or a part.
"""

from __future__ import annotations

from collections.abc import Iterable

from equip.answer._graph import ACTION_RELS, contiguous, kind_of, steps
from equip.answer.focus import cites_failure
from equip.schemas import AskRequest, Confidence, Evidence

STATED_RELS = frozenset({"FIXED_BY", "HAS_SPEC", "USES_PART"})


def complete_path(evidence: Evidence, need_cause: bool = False) -> bool:
    """A contiguous path reaches a procedure, spec or part (or a replacement chain). A question
    that cites a fault or symptom also needs cause -> procedure; any other question does not."""
    usable = [p for p in evidence.paths if contiguous(p)]
    if not any(
        s.rel in ACTION_RELS or s.rel == "SUPERSEDED_BY" for p in usable for s in p.steps
    ):
        return False
    if need_cause:
        return any(s.rel == "FIXED_BY" for p in usable for s in p.steps)
    return True


def text_confirmed(evidence: Evidence, cited: Iterable[str] | None = None) -> bool:
    """Every section behind a stated step or fact, and every section actually cited, was also
    returned by keyword or vector search. Graph-only sections never confirm."""
    by_text = {
        s.section_id
        for s in evidence.sections
        if {"keyword", "vector"} & set(s.found_by)
    }
    stated_steps = [s for s in steps(evidence.paths) if s.rel in STATED_RELS]
    stated = {s.section_id for s in stated_steps}
    nodes = {s.dst for s in stated_steps}
    stated |= {f.section_id for f in evidence.facts if f.node_id in nodes}
    required = stated | set(cited or ())
    return bool(stated) and required <= by_text


def verified_cause_on_path(evidence: Evidence) -> bool:
    """A cause node on a path has at least one verified repair, counted for this model by retrieval."""
    nodes = {n for s in steps(evidence.paths) for n in (s.src, s.dst)}
    return any(
        kind_of(n) == "cause" and evidence.verified_repairs.get(n, 0) > 0 for n in nodes
    )


RANK: dict[str, int] = {"low": 0, "medium": 1, "high": 2}


def assess(
    request: AskRequest, evidence: Evidence, cited: Iterable[str] | None = None
) -> tuple[Confidence, list[str]]:
    reasons: list[str] = []
    if not evidence.paths:
        return "low", ["Text search only: no graph path for this machine."]
    if not complete_path(evidence, cites_failure(request.question, evidence)):
        return "low", ["The graph path is incomplete, so no torque or part is stated."]
    reasons.append("Complete graph path for this model and serial.")
    confirmed = text_confirmed(evidence, cited)
    verified = verified_cause_on_path(evidence)
    reasons.append(
        "The cited sections were also found by text search."
        if confirmed
        else "Not every cited section was found by text search."
    )
    reasons.append(
        "A verified field repair matches a cause on the path for this model."
        if verified
        else "No verified field repair for a cause on this path."
    )
    if evidence.truncated:
        reasons.append("The graph budget was reached: the list may be incomplete.")
    if confirmed and verified and not evidence.truncated:
        return "high", reasons
    return "medium", reasons
