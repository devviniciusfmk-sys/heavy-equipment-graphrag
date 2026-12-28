"""Composer `template`: builds the answer from Evidence facts. No LLM, no key, no cost."""

from __future__ import annotations

import time
from itertools import pairwise

from equip.answer import refusal
from equip.answer._graph import (
    Analysis,
    analyze,
    chain,
    code_of,
    facts_by_node,
    kind_of,
    label,
    number_allowlist,
    sentence_case,
    steps,
)
from equip.answer._text import (
    MIN_QUOTE,
    fmt_value,
    norm_unit,
    part_codes,
    quantities,
    same_value,
    sentences,
    skips_safety,
    unbacked_numbers,
)
from equip.answer.confidence import assess, complete_path
from equip.answer.focus import cited_chain, cites_failure, focus
from equip.answer.verify import (
    enforce,
    failed,
    proven_safety,
    scope_violations,
    source_violations,
)
from equip.schemas import Answer, AskRequest, Citation, Evidence, Fact, SectionHit

MAX_TEXT = 1500
MAX_QUOTE = 240


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _pick_quote(
    section: SectionHit,
    allowed: list[Fact],
    prefer: list[str],
    numbers: list[float] | None = None,
    models: tuple[str, ...] = (),
    serials: tuple[int | None, ...] = (),
    want: tuple[float, str] | None = None,
) -> str | None:
    """A sentence of the section that is safe to show: no instruction to skip safety and no
    number with a unit or part code that is not an allowed fact."""
    values = [
        (f.value, norm_unit(f.unit)) for f in allowed if f.value is not None and f.unit
    ]
    codes = {code_of(f.node_id) for f in allowed if kind_of(f.node_id) == "part"}
    good = []
    for s in sentences(section.body):
        if not MIN_QUOTE <= len(s) <= MAX_QUOTE or skips_safety(s):
            continue
        if any(
            not any(same_value(q.value, v) and q.unit == u for v, u in values)
            for q in quantities(s)
        ):
            continue
        if any(c not in codes for c in part_codes(s)):
            continue
        if numbers is not None and unbacked_numbers(s, numbers, models, serials):
            continue
        if want is not None and not any(
            same_value(q.value, want[0]) and q.unit == want[1] for q in quantities(s)
        ):
            continue
        good.append(s)
    for p in prefer:
        for s in good:
            if p in s:
                return s
    return good[0] if good else None


def _citations(
    request: AskRequest,
    evidence: Evidence,
    section_ids: list[str],
    prefer: list[str],
    limit: int = 6,
) -> list[Citation]:
    by_id = {s.section_id: s for s in evidence.sections}
    numbers = number_allowlist(evidence)
    models = (request.machine.model or "", evidence.machine.model or "")
    serials = (request.machine.serial, evidence.machine.serial)
    out = []
    for sid in section_ids:
        sec = by_id.get(sid)
        quote = (
            _pick_quote(sec, evidence.facts, prefer, numbers, models, serials)
            if sec
            else None
        )
        if quote:
            out.append(Citation(section_id=sid, quote=quote))
        if len(out) >= limit:
            break
    return out


def _quote_for(
    request: AskRequest, evidence: Evidence, value: float, unit: str
) -> Citation | None:
    """A sentence of a returned section that states exactly this value and unit."""
    numbers = number_allowlist(evidence)
    models = (request.machine.model or "", evidence.machine.model or "")
    serials = (request.machine.serial, evidence.machine.serial)
    homes = {
        f.section_id
        for f in evidence.facts
        if f.value is not None and same_value(f.value, value)
    }
    home = [s for s in evidence.sections if s.section_id in homes]
    rest = [s for s in evidence.sections if s.section_id not in homes]
    for sec in [*home, *rest]:
        quote = _pick_quote(
            sec, evidence.facts, [], numbers, models, serials, (value, unit)
        )
        if quote:
            return Citation(section_id=sec.section_id, quote=quote)
    return None


def _cite_values(
    request: AskRequest, evidence: Evidence, text: str, citations: list[Citation]
) -> list[Citation] | None:
    """One more citation for each value written in the text that no quote holds yet.
    None when a value has no sentence that states it."""
    cited = [q for c in citations for q in quantities(c.quote)]
    out = list(citations)
    for q in quantities(text):
        if any(same_value(q.value, c.value) and q.unit == c.unit for c in cited):
            continue
        extra = _quote_for(request, evidence, q.value, q.unit)
        if extra is None:
            return None
        out.append(extra)
        cited.extend(quantities(extra.quote))
    return out


def _spec_line(fact: Fact, hide_value: bool = False) -> str:
    name = sentence_case(label(fact.node_id))
    if fact.value is None or hide_value:
        return f"{name}: see the cited section."
    return f"{name}: {fmt_value(fact.value)} {fact.unit or ''}".strip() + "."


def _part_lines(node: str, an: Analysis, facts: dict[str, Fact]) -> list[str]:
    nodes, cyclic = chain(node, an.sup)
    if cyclic:
        return [
            f"Part chain for {code_of(node)} is circular in the data; check the catalog."
        ]
    current = code_of(nodes[-1])
    if len(nodes) == 1:
        return [f"Part: {current}."]
    steps_txt = "; ".join(
        f"{code_of(a)} was superseded by {code_of(b)}" for a, b in pairwise(nodes)
    )
    return [f"Current part: {current}.", f"Replacement chain: {steps_txt}."]


def _asked_chain(
    request: AskRequest, evidence: Evidence, an: Analysis, lines: list[str]
) -> tuple[list[str], list[str]]:
    """The question names a part: write its whole replacement chain and the current part, even
    when no procedure block carries the part."""
    members = cited_chain(request.question, evidence)
    if not members:
        return [], []
    facts = facts_by_node(evidence)
    out: list[str] = []
    later = set(an.sup.values())
    for head in (n for n in members if n not in later):
        for ln in _part_lines(head, an, facts):
            if ln not in lines and ln not in out:
                out.append(ln)
    sections: list[str] = []
    for node in members:
        if node in facts:
            sections.append(facts[node].section_id)
    sections.extend(
        s.section_id for s in steps(evidence.paths) if s.rel == "SUPERSEDED_BY"
    )
    return out, sections


def _body_lines(
    an: Analysis,
    facts: dict[str, Fact],
    proven: dict[tuple[str, str], str],
    hide: frozenset[str] = frozenset(),
) -> tuple[list[str], list[str], list[str]]:
    lines: list[str] = []
    safety: list[str] = []
    stated_sections: list[str] = []
    if an.causes:
        lines.append(
            "Likely cause: " + "; ".join(label(c, facts) for c in an.causes[:3]) + "."
        )
    for block in an.blocks.values():
        kind = kind_of(block.node)
        head = "Procedure" if kind == "procedure" else label(block.node, facts)
        if kind == "procedure":
            lines.append(f"{head}: {label(block.node, facts)}.")
        if block.tools:
            lines.append(
                "Tools: " + ", ".join(label(t, facts) for t in block.tools) + "."
            )
        for spec in block.specs:
            f = facts.get(spec)
            if f is not None:
                lines.append(_spec_line(f, f.node_id in hide))
                stated_sections.append(f.section_id)
        for part in block.parts:
            lines.extend(_part_lines(part, an, facts))
            if part in facts:
                stated_sections.append(facts[part].section_id)
        for s in block.safety:
            name = proven.get((block.node, s))
            if name is not None:
                safety.append(name)
    return lines, _unique(safety), _unique(stated_sections)


class TemplateComposer:
    """Implements the `Composer` protocol of the frozen contract."""

    def __init__(
        self,
        known_models: frozenset[str] | None = refusal.DEFAULT_KNOWN_MODELS,
    ) -> None:
        self.known_models = known_models

    def compose(self, request: AskRequest, evidence: Evidence) -> Answer:
        t0 = time.perf_counter()
        full = evidence
        fc = focus(request, full)
        evidence = fc.evidence
        decision = refusal.precheck(request, evidence, self.known_models)
        if decision is None and fc.reason == "no_match":
            return refusal.refused("no_evidence", latency_ms=_ms(t0))
        if decision is not None:
            if decision.reason == "conflicting_sources":
                scope = scope_violations(request, evidence) + source_violations(
                    evidence, decision.facts
                )
                if scope:
                    return failed(scope, _ms(t0))
            refused = refusal.from_decision(decision, _ms(t0))
            if decision.reason == "conflicting_sources":
                refused = refused.model_copy(
                    update={"citations": self._conflict_citations(request, evidence, decision)}
                )
            return refused
        answer = self._build(request, evidence, _ms(t0))
        answer = answer.model_copy(update={"latency_ms": _ms(t0)})
        return enforce(request, evidence, answer)

    def _conflict_citations(
        self, request: AskRequest, evidence: Evidence, decision: refusal.Decision
    ) -> list[Citation]:
        """One citation for each section that disagrees, with a sentence that states its value."""
        out: list[Citation] = []
        for f in decision.facts:
            if f.value is None or not f.unit or any(c.section_id == f.section_id for c in out):
                continue
            sec = next((s for s in evidence.sections if s.section_id == f.section_id), None)
            quote = None
            if sec:
                want = (f.value, norm_unit(f.unit))
                quote = _pick_quote(sec, [f], [], None, (), (), want) or _pick_quote(
                    sec, [f], [], None, (), ()
                )
            if quote:
                out.append(Citation(section_id=f.section_id, quote=quote))
        return out

    def _build(
        self, request: AskRequest, evidence: Evidence, latency_ms: int
    ) -> Answer:
        confidence, reasons = assess(request, evidence)
        model, serial = request.machine.model, request.machine.serial
        head = f"{model}, serial {serial}." if serial is not None else f"{model}."
        if confidence == "low" or not complete_path(
            evidence, cites_failure(request.question, evidence)
        ):
            return self._text_only(request, evidence, head, reasons, latency_ms)
        facts = facts_by_node(evidence)
        an = analyze(evidence)
        hide = frozenset(
            f.node_id
            for f in evidence.facts
            if f.value is not None
            and f.unit
            and _quote_for(request, evidence, f.value, norm_unit(f.unit)) is None
        )
        lines, safety, stated = _body_lines(
            an, facts, proven_safety(request, evidence), hide
        )
        chain_lines, chain_sections = _asked_chain(request, evidence, an, lines)
        lines.extend(chain_lines)
        stated.extend(chain_sections)
        if evidence.truncated:
            lines.append(
                "The graph search hit its limit, so this list may be incomplete."
            )
        text = head + "\n" + "\n".join(lines)
        edge_sections = _unique([s.section_id for s in steps(evidence.paths)])
        prefer = [fmt_value(f.value) for f in evidence.facts if f.value is not None]
        citations = _citations(
            request, evidence, _unique(stated + edge_sections), prefer
        )
        with_values = _cite_values(request, evidence, text, citations)
        if with_values is None:
            return self._text_only(request, evidence, head, reasons, latency_ms)
        citations = with_values
        confidence, reasons = assess(
            request, evidence, [c.section_id for c in citations]
        )
        return Answer(
            status="answered",
            text=text[:MAX_TEXT],
            safety=safety,
            citations=citations,
            paths=list(evidence.paths),
            confidence=confidence,
            confidence_reasons=reasons,
            composer="template",
            latency_ms=latency_ms,
        )

    def _text_only(
        self,
        request: AskRequest,
        evidence: Evidence,
        head: str,
        reasons: list[str],
        latency_ms: int,
    ) -> Answer:
        ids = [s.section_id for s in evidence.sections]
        citations = _citations(request, evidence, ids, [], limit=3)
        if not citations:
            return refusal.refused("no_evidence", latency_ms=latency_ms)
        text = (
            f"{head}\nI found related sections, but no complete graph path for this machine. "
            "I will not state a torque, pressure or part number from text alone. "
            "Read the cited sections."
        )
        return Answer(
            status="answered",
            text=text,
            citations=citations,
            paths=[],
            confidence="low",
            confidence_reasons=reasons,
            composer="template",
            latency_ms=latency_ms,
        )


def _ms(t0: float) -> int:
    return max(0, round((time.perf_counter() - t0) * 1000))
