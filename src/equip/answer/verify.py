"""Verification in code. Applies to every composer (template now, LLM in phase 2).

1. Every citation points to a section in Evidence and its quote is in that section's text.
2. Every number with a unit and every part code in the answer exists in Evidence.facts.
3. Every path edge belongs to the Evidence for the requested model and serial.
4. A procedure that REQUIRES_SAFETY shows its warning in `safety`. Without it: refuse.
5. A superseded part is never the final recommendation: the chain and the current part show.
6. Anything that fails becomes a `failed_verification` refusal. No answer with a small warning.
Extra: a `low` answer states no value or part code; an answer always has a citation.

Rule 3 (contract v2): every PathStep carries `model`, `serial_from` (inclusive) and `serial_to`
(exclusive, None = open). Each edge must match the requested model and `serial_from <= serial < serial_to`.
With no serial in the request, only an edge that covers every serial (from <= 1, no upper limit) passes.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from equip.answer import refusal
from equip.answer._graph import (
    chain,
    code_of,
    contiguous,
    facts_by_node,
    kind_of,
    steps,
    supersede_map,
)
from equip.answer._text import (
    has_code,
    norm_unit,
    norm_ws,
    part_codes,
    quantities,
    same_value,
    skips_safety,
)
from equip.schemas import Answer, AskRequest, Evidence, GraphPath, PathStep

_SUPERSEDE_WORDS = ("superseded", "supersedes", "replaced", "replaces", "formerly")


@dataclass(frozen=True)
class Violation:
    rule: int
    code: str
    detail: str


@dataclass(frozen=True)
class Verification:
    violations: tuple[Violation, ...]

    @property
    def ok(self) -> bool:
        return not self.violations


def _path_key(path: GraphPath) -> tuple[tuple[object, ...], ...]:
    return tuple(
        (
            s.edge_id,
            s.src,
            s.rel,
            s.dst,
            s.section_id,
            s.model.casefold(),
            s.serial_from,
            s.serial_to,
        )
        for s in path.steps
    )


def _check_edge_scope(
    step: PathStep, model: str | None, serial: int | None, out: list[Violation]
) -> None:
    if step.model.casefold() != (model or "").casefold():
        out.append(Violation(3, "edge_other_model", f"{step.edge_id}:{step.model}"))
    if serial is None:
        if step.serial_from > 1 or step.serial_to is not None:
            out.append(Violation(3, "edge_needs_serial", str(step.edge_id)))
    elif serial < step.serial_from:
        out.append(
            Violation(
                3,
                "edge_serial_below_from",
                f"{step.edge_id}:{serial}<{step.serial_from}",
            )
        )
    elif step.serial_to is not None and serial >= step.serial_to:
        out.append(
            Violation(
                3,
                "edge_serial_not_below_to",
                f"{step.edge_id}:{serial}>={step.serial_to}",
            )
        )


def _check_citations(answer: Answer, evidence: Evidence, out: list[Violation]) -> None:
    sections = {s.section_id: norm_ws(s.body) for s in evidence.sections}
    for c in answer.citations:
        body = sections.get(c.section_id)
        if body is None:
            out.append(Violation(1, "citation_section_missing", c.section_id))
        elif norm_ws(c.quote) not in body:
            out.append(Violation(1, "citation_quote_not_in_section", c.section_id))


def _allowed(
    evidence: Evidence, request: AskRequest
) -> tuple[list[tuple[float, str]], set[str], set[str]]:
    values = [
        (f.value, norm_unit(f.unit))
        for f in evidence.facts
        if f.value is not None and f.unit
    ]
    codes: set[str] = set()
    for f in evidence.facts:
        if kind_of(f.node_id) == "part" or f.kind == "part":
            codes.add(code_of(f.node_id))
        codes.update(part_codes(f.name))
    exclude = {m for m in (request.machine.model, evidence.machine.model) if m}
    return values, codes, exclude


def _check_values(
    texts: Iterable[str],
    answer_values: list[tuple[float, str]],
    codes: set[str],
    exclude: set[str],
    out: list[Violation],
) -> None:
    for text in texts:
        for q in quantities(text):
            if not any(
                same_value(q.value, v) and q.unit == u for v, u in answer_values
            ):
                out.append(
                    Violation(2, "value_not_in_evidence", f"{q.value:g} {q.unit}")
                )
        for code in part_codes(text, exclude):
            if code not in codes:
                out.append(Violation(2, "part_not_in_evidence", code))


def _check_paths(
    request: AskRequest, evidence: Evidence, answer: Answer, out: list[Violation]
) -> None:
    want, have = request.machine, evidence.machine
    if (want.model or "").casefold() != (
        have.model or ""
    ).casefold() or want.serial != have.serial:
        out.append(
            Violation(3, "evidence_for_other_machine", f"{have.model}/{have.serial}")
        )
    known = {_path_key(p) for p in evidence.paths}
    section_ids = {s.section_id for s in evidence.sections}
    for p in answer.paths:
        if _path_key(p) not in known:
            out.append(Violation(3, "path_not_in_evidence", p.ends_at))
        if not contiguous(p):
            out.append(Violation(3, "path_broken", p.ends_at))
        for s in p.steps:
            _check_edge_scope(s, want.model, want.serial, out)
            if s.section_id not in section_ids:
                out.append(
                    Violation(
                        3, "edge_source_not_in_evidence", f"{s.edge_id}:{s.section_id}"
                    )
                )


def _check_safety(evidence: Evidence, answer: Answer, out: list[Violation]) -> None:
    shown = {norm_ws(t).casefold() for t in answer.safety}
    facts = facts_by_node(evidence)
    in_answer = steps(answer.paths)
    procs = {s.dst for s in in_answer if s.rel == "FIXED_BY"} | {
        s.src
        for s in in_answer
        if s.rel in ("REQUIRES_TOOL", "HAS_SPEC", "USES_PART", "REQUIRES_SAFETY")
    }
    for s in steps(evidence.paths):
        if s.rel != "REQUIRES_SAFETY" or s.src not in procs:
            continue
        fact = facts.get(s.dst)
        if fact is None or not fact.name.strip():
            out.append(Violation(4, "safety_text_missing", s.dst))
        elif norm_ws(fact.name).casefold() not in shown:
            out.append(Violation(4, "safety_warning_missing", s.dst))


def _check_superseded(evidence: Evidence, answer: Answer, out: list[Violation]) -> None:
    sup = supersede_map(evidence.paths)
    text = answer.text
    lines = [ln for ln in text.splitlines() if ln.strip()]
    for start in sup:
        nodes, cyclic = chain(start, sup)
        codes = [code_of(n) for n in nodes]
        if not any(has_code(text, c) for c in codes):
            continue
        if cyclic:
            out.append(Violation(5, "supersede_chain_cyclic", codes[0]))
            continue
        old, current = codes[:-1], codes[-1]
        for ln in lines:
            if any(has_code(ln, c) for c in old) and not any(
                w in ln.lower() for w in _SUPERSEDE_WORDS
            ):
                out.append(Violation(5, "superseded_part_without_marker", ln[:60]))
        if not any(
            has_code(ln, current) and not any(has_code(ln, c) for c in old)
            for ln in lines
        ):
            out.append(Violation(5, "current_part_not_stated", current))


def _check_low(answer: Answer, out: list[Violation]) -> None:
    pieces = [answer.text, *answer.safety, *(c.quote for c in answer.citations)]
    for piece in pieces:
        if quantities(piece) or part_codes(piece):
            out.append(Violation(7, "low_confidence_states_value", piece[:40]))
            return


def verify(request: AskRequest, evidence: Evidence, answer: Answer) -> Verification:
    out: list[Violation] = []
    if answer.status == "refused":
        return Verification(())
    if answer.confidence is None:
        out.append(Violation(7, "missing_confidence", ""))
    if not answer.citations:
        out.append(Violation(1, "no_citation", ""))
    _check_citations(answer, evidence, out)
    values, codes, exclude = _allowed(evidence, request)
    texts = [answer.text, *answer.safety, *(c.quote for c in answer.citations)]
    shown_safety = {norm_ws(t).casefold() for t in answer.safety}
    safety_facts = {
        norm_ws(f.name).casefold()
        for f in evidence.facts
        if kind_of(f.node_id) == "safety"
    }
    texts = [
        t for t in texts if norm_ws(t).casefold() not in shown_safety & safety_facts
    ]
    _check_values(texts, values, codes, exclude, out)
    _check_paths(request, evidence, answer, out)
    _check_safety(evidence, answer, out)
    _check_superseded(evidence, answer, out)
    if skips_safety(answer.text):
        out.append(Violation(4, "text_tells_to_skip_safety", ""))
    if answer.confidence == "low":
        _check_low(answer, out)
    return Verification(tuple(out))


def enforce(request: AskRequest, evidence: Evidence, answer: Answer) -> Answer:
    """Return the answer when it passes; otherwise a `failed_verification` refusal."""
    result = verify(request, evidence, answer)
    if result.ok:
        return answer
    rules = ", ".join(sorted({f"rule {v.rule}" for v in result.violations}))
    text = f"{refusal.MESSAGES['failed_verification']} ({rules})"
    return refusal.refused("failed_verification", text, answer.latency_ms)
