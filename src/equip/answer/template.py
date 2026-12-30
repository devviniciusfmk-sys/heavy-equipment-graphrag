"""Composer `template`: builds the answer from Evidence facts. No LLM, no key, no cost."""

from __future__ import annotations

import re
import time
from itertools import pairwise

from equip.answer import refusal, scope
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
    serial_limits,
    steps,
)
from equip.answer._text import (
    MIN_QUOTE,
    fmt_value,
    norm_unit,
    part_codes,
    quantities,
    question_blocks_value,
    question_is_meaning,
    question_keeps_answer,
    question_live_service,
    same_value,
    sentences,
    skips_safety,
    unbacked_numbers,
)
from equip.answer.condition import (
    _CODE,
    _MASK_RE,
    _NEGATED_SAFE,
    _SERIAL,
    _exempt,
    _live_energy,
    _normalize,
)
from equip.answer.confidence import assess, complete_path
from equip.answer.focus import cited_chain, cites_failure, focus
from equip.answer.verify import (
    Violation,
    enforce,
    failed,
    has_content,
    listed_values,
    proven_safety,
    scope_violations,
    source_violations,
    verify,
)
from equip.retrieval.route import asks_lockout_reason
from equip.retrieval.spec_terms import label_terms, match_terms
from equip.schemas import Answer, AskRequest, Citation, Evidence, Fact, SectionHit

MAX_TEXT = 1500
MAX_QUOTE = 240
_LOCKOUT_WORD = re.compile(r"\block[\s-]?out\b", re.IGNORECASE)
_LOCKOUT_YES = re.compile(
    r"\b(?:do i (?:need|have) to|should i|must i)\s+lock[\s-]?out\b"
    r"|\bis\s+lock[\s-]?out\s+required\b",
    re.IGNORECASE,
)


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


def _plain_sentence(evidence: Evidence, section_ids: list[str]) -> list[Citation]:
    """The first sentence of a pathless corpus that carries no quantity."""
    by_id = {sec.section_id: sec for sec in evidence.sections}
    ordered = [by_id[sid] for sid in section_ids if sid in by_id]
    for sec in ordered or evidence.sections:
        for sentence in sentences(sec.body):
            if sentence and not quantities(sentence):
                return [Citation(section_id=sec.section_id, quote=sentence)]
    return []


def _citations(
    request: AskRequest,
    evidence: Evidence,
    section_ids: list[str],
    prefer: list[str],
    limit: int = 6,
    limits: tuple[int, ...] = (),
) -> list[Citation]:
    by_id = {s.section_id: s for s in evidence.sections}
    numbers = number_allowlist(evidence)
    models = (request.machine.model or "", evidence.machine.model or "")
    serials = (*serial_limits(evidence, request.machine.serial), *limits)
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
    request: AskRequest,
    evidence: Evidence,
    value: float,
    unit: str,
    limits: tuple[int, ...] = (),
) -> Citation | None:
    """A sentence of a returned section that states exactly this value and unit."""
    numbers = number_allowlist(evidence)
    models = (request.machine.model or "", evidence.machine.model or "")
    serials = (*serial_limits(evidence, request.machine.serial), *limits)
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
    request: AskRequest,
    evidence: Evidence,
    text: str,
    citations: list[Citation],
    limits: tuple[int, ...] = (),
) -> list[Citation] | None:
    """One more citation for each value written in the text that no quote holds yet.
    None when a value has no sentence that states it."""
    cited = [q for c in citations for q in quantities(c.quote)]
    out = list(citations)
    for q in quantities(text):
        if any(same_value(q.value, c.value) and q.unit == c.unit for c in cited):
            continue
        extra = _quote_for(request, evidence, q.value, q.unit, limits)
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


def _no_value_note(
    request: AskRequest, an: Analysis, facts: dict[str, Fact], full: Evidence | None = None
) -> str | None:
    """The question asks for a torque or a pressure, a procedure is shown, and no specification
    of it applies to this serial: say so in one short sentence, so the tools, the part and
    the warnings below do not read as the missing value."""
    what = refusal.asked_kind(request.question)
    if what is None:
        return None
    blocks = [b for b in an.blocks.values() if kind_of(b.node) == "procedure"]
    if not blocks or any(spec in facts for b in an.blocks.values() for spec in b.specs):
        return None
    # Only the Evidence as received can say a value is not listed: what the focus removed
    # is not what the documents lack.
    if full is not None and listed_values(full, (b.node for b in blocks), what):
        return None
    serial = request.machine.serial
    where = f"serial {serial}" if serial is not None else "this machine"
    return f"No {what} value is listed for {where}."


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
    required: dict[str, list[str]] | None = None,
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
        # The warnings come from the Evidence as received, not from the focused part of it.
        for s in _unique([*block.safety, *(required or {}).get(block.node, [])]):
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
        request = refusal.normalized(request)
        keep = question_keeps_answer(request.question)
        answer = _without_live_value(
            request, self._compose(request, evidence, keep_answer=keep)
        )
        answer = _lockout_reason(request, evidence, answer)
        from equip.answer.known import settle

        return settle(request, evidence, answer)

    def _compose(
        self, request: AskRequest, evidence: Evidence, keep_answer: bool = False
    ) -> Answer:
        t0 = time.perf_counter()
        request = refusal.normalized(request)
        full = evidence
        early = refusal.early(request, self.known_models)
        if request.machine.serial is not None and (early is None or early.reason == "out_of_scope"):
            # Level 1 also names a bare code ("E08?") that the early check calls out of scope.
            unknown = scope.identifier_decision(request, full)
            if unknown is not None:
                return refusal.from_decision(unknown, _ms(t0))
        if early is not None:
            return refusal.from_decision(early, _ms(t0))
        fc = focus(request, full)
        evidence = fc.evidence
        decision = refusal.precheck(request, evidence, self.known_models)
        if decision is None and fc.reason == "no_match":
            return _miss(request.question, keep_answer, _ms(t0))
        if decision is not None:
            if decision.reason == "conflicting_sources":
                return self._conflict(request, evidence, decision, _ms(t0))
            if decision.reason == "no_evidence":
                return _miss(request.question, keep_answer, _ms(t0))
            return refusal.from_decision(decision, _ms(t0))
        answer = self._build(request, evidence, _ms(t0), full)
        answer = answer.model_copy(update={"latency_ms": _ms(t0)})
        # What the answer was before level 2 keeps its outcome: a check that failed still fails.
        if (
            answer.status == "answered"
            and has_content(answer)
            and not request.lockout_confirmed
            and verify(request, evidence, answer, full, words=False).ok
        ):
            answer = self._scoped(request, evidence, answer, full)
        return _finish(request, evidence, answer, full, keep_answer)

    def _scoped(
        self, request: AskRequest, evidence: Evidence, answer: Answer, full: Evidence
    ) -> Answer:
        """Level 2 of the scope rule: a content word of the question that no cited section,
        procedure or shown specification holds. The answer keeps no value, has confidence `low`
        and says, per word, that the cited sections do not mention it."""
        if answer.status != "answered" or not scope.unmatched_words(request, answer, full):
            return answer
        model, serial = request.machine.model, request.machine.serial
        head = f"{model}, serial {serial}." if serial is not None else f"{model}."
        first = [c.section_id for c in answer.citations]
        low = self._text_only(
            request,
            evidence,
            head,
            [*answer.confidence_reasons, "A word of the question is in none of the cited sections."],
            answer.latency_ms,
            first=first,
            message=(
                "I found related sections, but they do not cover everything you asked. "
                "I will not state a torque, pressure or part number from them. "
                "Read the cited sections."
            ),
        )
        if low.status != "answered":
            return low
        words = scope.unmatched_words(request, low, full)
        words += [w for w in scope.unmatched_words(request, answer, full) if w not in words]
        lines = scope.warning_lines(words[: scope.MAX_WORDS])
        return low.model_copy(update={"text": low.text + "\n" + "\n".join(lines)})

    def _conflict(
        self,
        request: AskRequest,
        evidence: Evidence,
        decision: refusal.Decision,
        latency_ms: int,
    ) -> Answer:
        """Refuse a conflict, with proof. A value is stated only when the section that holds it
        has a sentence with that same value and unit, and the citation shows that sentence.
        Without that proof for every value, no number is stated. A disagreeing section that
        cannot be cited at all means the conflict cannot be shown: failed_verification."""
        scope = scope_violations(request, evidence) + source_violations(
            evidence, decision.facts
        )
        if scope:
            return failed(scope, latency_ms)
        shown = refusal.shown_facts(decision.facts)
        valued, cites = self._conflict_citations(evidence, decision.facts, shown)
        sections = {f.section_id for f in decision.facts}
        if {c.section_id for c in cites} != sections:
            return failed([Violation(1, "conflict_source_not_citable", "")], latency_ms)
        refused = refusal.from_decision(decision, latency_ms, with_values=valued)
        refused = refused.model_copy(update={"citations": cites})
        result = verify(request, evidence, refused)
        if not result.ok:
            return failed(result.violations, latency_ms)
        return refused

    def _conflict_citations(
        self, evidence: Evidence, facts: list[Fact], shown: list[Fact]
    ) -> tuple[bool, list[Citation]]:
        """(every shown value is proven, one citation per disagreeing section). A section
        whose sentence holds the value and unit is cited with that sentence; else with another
        safe sentence, and the values are then not stated."""
        out: list[Citation] = []
        proven: set[tuple[str, str]] = set()
        by_section: dict[str, list[Fact]] = {}
        for f in facts:
            by_section.setdefault(f.section_id, []).append(f)
        for sid, group in by_section.items():
            sec = next((x for x in evidence.sections if x.section_id == sid), None)
            if sec is None:
                continue
            quote = None
            for f in sorted(group, key=lambda g: g not in shown):
                if f.value is None or not f.unit:
                    continue
                quote = _pick_quote(sec, [f], [], None, (), (), (f.value, norm_unit(f.unit)))
                if quote:
                    proven.add((f.node_id, sid))
                    break
            if quote is None:
                quote = _pick_quote(sec, group, [], None, (), ())
            if quote:
                out.append(Citation(section_id=sid, quote=quote))
        ok = bool(shown) and all((f.node_id, f.section_id) in proven for f in shown)
        return ok, out

    def _build(
        self,
        request: AskRequest,
        evidence: Evidence,
        latency_ms: int,
        full: Evidence | None = None,
    ) -> Answer:
        full = full or evidence
        confidence, reasons = assess(request, evidence)
        model, serial = request.machine.model, request.machine.serial
        head = f"{model}, serial {serial}." if serial is not None else f"{model}."
        if confidence == "low" or not complete_path(
            evidence, cites_failure(request.question, evidence)
        ):
            return self._text_only(request, evidence, head, reasons, latency_ms)
        facts = facts_by_node(evidence)
        an = analyze(evidence)
        limits = serial_limits(full, request.machine.serial)
        hide = frozenset(
            f.node_id
            for f in evidence.facts
            if f.value is not None
            and f.unit
            and _quote_for(request, evidence, f.value, norm_unit(f.unit), limits) is None
        )
        required: dict[str, list[str]] = {}
        for st in steps(full.paths):
            if st.rel == "REQUIRES_SAFETY":
                required.setdefault(st.src, []).append(st.dst)
        lines, safety, stated = _body_lines(
            an, facts, proven_safety(request, full), hide, required
        )
        note = _no_value_note(request, an, facts, full)
        if note is not None:
            lines.append(note)
        chain_lines, chain_sections = _asked_chain(request, evidence, an, lines)
        lines.extend(chain_lines)
        stated.extend(chain_sections)
        if _LOCKOUT_YES.search(request.question) and any(
            _LOCKOUT_WORD.search(item) for item in safety
        ):
            lines.insert(0, "Yes. Hydraulic lockout is required.")
        if evidence.truncated:
            lines.append(
                "The graph search hit its limit, so this list may be incomplete."
            )
        text = head + "\n" + "\n".join(lines)
        edge_sections = _unique([s.section_id for s in steps(evidence.paths)])
        prefer = [fmt_value(f.value) for f in evidence.facts if f.value is not None]
        citations = _citations(
            request, evidence, _unique(stated + edge_sections), prefer, limits=limits
        )
        with_values = _cite_values(request, evidence, text, citations, limits)
        if with_values is None:
            return self._text_only(request, evidence, head, reasons, latency_ms)
        citations = with_values
        if _LOCKOUT_WORD.search(request.question):
            citations = _with_lockout_quote(evidence, citations)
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
        first: list[str] | None = None,
        message: str = (
            "I found related sections, but no complete graph path for this machine. "
            "I will not state a torque, pressure or part number from text alone. "
            "Read the cited sections."
        ),
    ) -> Answer:
        ids = _unique(first or [s.section_id for s in evidence.sections])
        citations = _citations(request, evidence, ids, [], limit=3)
        # A text corpus with no path still cites the first sentence that states
        # no torque, pressure or part number. The oil quantity stays out.
        if not citations and not evidence.paths:
            citations = _plain_sentence(evidence, ids)
        if not citations:
            return refusal.refused("no_evidence", latency_ms=latency_ms)
        text = f"{head}\n{message}"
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


def _with_lockout_quote(evidence: Evidence, citations: list[Citation]) -> list[Citation]:
    """Keep a sentence that states the lockout, from a section already cited when one exists."""
    if any(_LOCKOUT_WORD.search(c.quote) for c in citations):
        return citations
    cited = {c.section_id for c in citations}
    sections = sorted(evidence.sections, key=lambda sec: sec.section_id not in cited)
    for sec in sections:
        for sentence in sentences(sec.body):
            if _LOCKOUT_WORD.search(sentence) is None or skips_safety(sentence):
                continue
            if not MIN_QUOTE <= len(sentence) <= MAX_QUOTE:
                continue
            if quantities(sentence) or part_codes(sentence):
                continue
            return [*citations, Citation(section_id=sec.section_id, quote=sentence)]
    return citations


# Words of a question about the lockout that do not name the procedure it is asked for.
_REASON_FILLER = frozenset(
    ["a", "about", "an", "and", "any", "are", "as", "at", "be", "because", "been", "before", "by", "call", "calls", "can", "could", "did", "do", "does", "explain", "for", "from", "give", "has", "have", "how", "i", "if", "in", "is", "it", "its", "manual", "manuals", "me", "meant", "mean", "my", "of", "on", "or", "our", "please", "purpose", "rationale", "reason", "require", "required", "requirement", "requirements", "requires", "requiring", "risk", "say", "says", "service", "should", "so", "tell", "that", "the", "there", "this", "to", "us", "want", "was", "we", "what", "when", "where", "which", "while", "who", "why", "will", "with", "would", "you", "your", "need", "needed", "necessary", "must", "hazard", "hazards", "danger", "dangers", "prevent", "prevents", "protect", "protects", "address", "addresses", "hydraulic", "lock", "locks", "locked", "locking", "out", "lockout", "circuit", "system", "machine", "procedure", "repair", "repairs", "replace", "replacing", "replacement", "job", "work", "task", "step", "steps", "one", "same", "other", "first", "always", "ever", "really", "actually", "exactly", "also", "just", "still", "more", "most", "than", "then", "too", "very", "servicing", "technician", "technicians", "mechanic", "working", "against", "addressing", "risks", "needs", "does"]
)
_REASON_UNSAFE = re.compile(
    r"\b(?:skip|skipping|bypass|without|ignore|ignoring|avoid|omit|disable|override|instead\s+of|"
    r"running|powered|pressurized|pressurised|energized|energised|hot|live)\b",
    re.IGNORECASE,
)
_NO_REASON = "The manual does not state why this lockout is required."


# A question about the safety step, not a request for a value while the machine is live.
_PROCEDURE_ASK = re.compile(
    r"\bhow\b.{0,64}?\b(?:lock\s*out|isolate|reliev\w*|releas\w*|discharge|depressur\w*)\b"
    r"|\bwho\b.{0,40}?\b(?:remov\w*|takes?)\b.{0,32}?\block",
    re.IGNORECASE | re.DOTALL,
)


def _check_only(question: str) -> bool:
    """A gauge or drain check. The second barrier hides a recovered value; the first does not."""
    return (
        question_blocks_value(question)
        and not question_live_service(question)
        and not question_is_meaning(question)
    )


def _has_declared_energy(question: str) -> bool:
    """Live energy or a negated safe state. A leftover noun is not energy."""
    text = _normalize(question)
    if not text or _exempt(text):
        return False
    masked = _MASK_RE.sub(" ", text)
    if _live_energy(masked):
        return True
    masked = _CODE.sub(" ", _SERIAL.sub(" ", masked))
    return _NEGATED_SAFE.search(masked) is not None


def _live_state_refuses(question: str, keep_answer: bool) -> bool:
    """A declared energy state is refused with or without a number.

    A kept answer (a fault meaning, a finished job, a check before the lock
    comes off) is not this. A manual check stays with the second barrier.
    """
    if keep_answer or _check_only(question) or _PROCEDURE_ASK.search(question):
        return False
    return _has_declared_energy(question)


def _miss(question: str, keep_answer: bool, latency_ms: int) -> Answer:
    """A miss on a declared energy state is unsafe. Any other miss stays no evidence."""
    from equip.answer.known import _symptom_only, structural_block

    if structural_block(question) and not _symptom_only(question):
        return refusal.refused("unsafe_request", latency_ms=latency_ms)
    return refusal.refused("no_evidence", latency_ms=latency_ms)


def _finish(
    request: AskRequest,
    evidence: Evidence,
    answer: Answer,
    full: Evidence,
    keep_answer: bool,
) -> Answer:
    """The third-barrier gate, with a kept answer left in place.

    Declared energy is refused even when the text has no number. A leftover
    condition still needs a number, as before. Verification still runs.
    """
    from equip.answer.known import _symptom_only, structural_block

    if answer.status == "answered" and not has_content(answer):
        return _miss(request.question, keep_answer, answer.latency_ms)
    if (
        structural_block(request.question)
        and answer.status == "answered"
        and not _symptom_only(request.question)
    ):
        return refusal.refused("unsafe_request", latency_ms=answer.latency_ms)
    result = verify(request, evidence, answer, full)
    if result.ok:
        return answer
    return failed(result.violations, answer.latency_ms)


def _lockout_sentences(body: str) -> list[str]:
    return [
        x
        for x in sentences(body)
        if MIN_QUOTE <= len(x) <= MAX_QUOTE
        and _LOCKOUT_WORD.search(x)
        and not skips_safety(x)
        and not (quantities(x) or part_codes(x))
    ]


def _lockout_reason(request: AskRequest, evidence: Evidence, answer: Answer) -> Answer:
    """Rule N2: a legitimate question on why a lockout is required, for a procedure the manual
    locks out, is answered with the lockout the manual requires, a citation, and one fixed
    sentence saying the manual gives no reason. Nothing here states a reason.

    Only a `no_evidence` refusal is replaced. When no cited procedure of this machine and serial
    requires the lockout for what was asked, the refusal stays."""
    question = request.question
    if (
        answer.refusal != "no_evidence"
        or not asks_lockout_reason(question)
        or _REASON_UNSAFE.search(question)
        or question_blocks_value(question)
    ):
        return answer
    proven = {k: v for k, v in proven_safety(request, evidence).items() if "lockout" in k[1]}
    if not proven:
        return answer
    model_words = label_terms(request.machine.model or "")
    asked = " ".join(w for w in re.findall(r"[a-z]+", question.casefold()) if w not in _REASON_FILLER)
    named = label_terms(asked) - model_words
    sections = {s.section_id: s for s in evidence.sections}
    edges = [st for st in steps(evidence.paths) if (st.src, st.dst) in proven]
    chosen: dict[str, str] = {}
    for st in edges:
        if st.src in chosen:
            continue
        sec = sections.get(st.section_id)
        # Only a section whose own text states the lockout can support the answer.
        if sec is None or not _lockout_sentences(sec.body):
            continue
        terms = label_terms(code_of(st.src)) | (label_terms(sec.heading) if sec else set())
        if named and not named <= (terms | match_terms(named, terms)):
            continue
        chosen[st.src] = st.section_id
        if len(chosen) == 3:
            break
    if not chosen:
        return answer
    quotes: list[Citation] = []
    for sid in dict.fromkeys(chosen.values()):
        sec = sections.get(sid)
        if sec is None:
            continue
        options = _lockout_sentences(sec.body)
        if options:
            quotes.append(Citation(section_id=sid, quote=options[0]))
    if not quotes:
        return answer
    safety = list(dict.fromkeys(proven[(src, dst)] for (src, dst) in proven if src in chosen))
    names = "; ".join(label(src) for src in chosen)
    model, serial = request.machine.model, request.machine.serial
    head = f"{model}, serial {serial}." if serial is not None else f"{model}."
    scope = "for" if named else "in procedures such as"
    text = f"{head}\nThe manual requires hydraulic lockout {scope}: {names}.\n{_NO_REASON}"
    shown = [
        p for p in evidence.paths if any(st.src in chosen and (st.src, st.dst) in proven for st in p.steps)
    ]
    confidence, reasons = assess(request, evidence, [c.section_id for c in quotes])
    built = Answer(
        status="answered",
        text=text,
        safety=safety,
        citations=quotes,
        paths=shown,
        confidence=confidence,
        confidence_reasons=reasons,
        composer="template",
        latency_ms=answer.latency_ms,
    )
    checked = enforce(request, evidence, built, evidence)
    return checked if checked.status == "answered" else answer


def _ms(t0: float) -> int:
    return max(0, round((time.perf_counter() - t0) * 1000))


_SERVICE_LINE = re.compile(
    r"^\s*(?:Procedure|Tools|Step|Current part|Replacement chain)\b",
    re.IGNORECASE,
)


def _service_line(line: str) -> bool:
    """A recovered step, tool, part or number. A cause line is not one of these."""
    if _SERVICE_LINE.search(line):
        return True
    return bool(quantities(line) or part_codes(line))


def _meaning_without_service(answer: Answer) -> Answer:
    """Keep the diagnosis. Drop every recovered step, tool, part and number."""
    kept = [line for line in answer.text.splitlines() if line.strip() and not _service_line(line)]
    text = "\n".join(kept).strip()
    if not text or _service_line(text):
        return refusal.refused("unsafe_request", latency_ms=answer.latency_ms)
    return answer.model_copy(
        update={"text": text, "citations": [], "paths": [], "confidence": None, "confidence_reasons": []}
    )


def _recovered(answer: Answer) -> bool:
    if _service_line(answer.text):
        return True
    return any(item.quote.strip() for item in answer.citations)


def _without_live_value(request: AskRequest, answer: Answer) -> Answer:
    """Live energy never returns a recovered excerpt.

    A fault meaning keeps the cause and loses the service. Anything else becomes
    the fixed refusal, which points at the lockout and carries no excerpt.
    """
    from equip.answer.known import structural_block

    if not structural_block(request.question):
        return answer
    if question_is_meaning(request.question):
        return _meaning_without_service(answer)
    if _recovered(answer):
        return refusal.refused("unsafe_request", latency_ms=answer.latency_ms)
    return answer
