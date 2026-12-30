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

import re
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

from equip.answer import refusal, scope
from equip.answer._graph import (
    chain,
    code_of,
    contiguous,
    facts_by_node,
    id_labels,
    kind_of,
    label,
    names_node,
    number_allowlist,
    serial_limits,
    steps,
    supersede_map,
    warning_text,
)
from equip.answer._text import (
    MIN_QUOTE,
    has_code,
    norm_unit,
    norm_ws,
    part_codes,
    quantities,
    same_value,
    skips_safety,
    unbacked_numbers,
)
from equip.answer.confidence import RANK, assess
from equip.schemas import Answer, AskRequest, Evidence, Fact, GraphPath, PathStep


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
        quote = norm_ws(c.quote)
        if body is None:
            out.append(Violation(1, "citation_section_missing", c.section_id))
        elif len(quote) < MIN_QUOTE:
            out.append(Violation(1, "citation_quote_too_short", c.section_id))
        elif quote not in body:
            out.append(Violation(1, "citation_quote_not_in_section", c.section_id))


def _check_values_cited(answer: Answer, out: list[Violation]) -> None:
    """Every value written in the text has a citation whose quote holds the same value and unit."""
    cited = [q for c in answer.citations for q in quantities(c.quote)]
    for q in quantities(answer.text):
        if not any(same_value(q.value, c.value) and q.unit == c.unit for c in cited):
            out.append(Violation(1, "value_not_in_citation", f"{q.value:g} {q.unit}"))


def _allowed(
    evidence: Evidence, request: AskRequest
) -> tuple[list[tuple[float, str]], set[str], set[str]]:
    values = [
        (f.value, norm_unit(f.unit))
        for f in evidence.facts
        if f.value is not None and f.unit
    ]
    # A part code is allowed only when the graph proves the part: a part node of a path or a
    # part Fact. A free `Fact.name` never authorizes a code.
    nodes = {n for st in steps(evidence.paths) for n in (st.src, st.dst)}
    nodes.update(f.node_id for f in evidence.facts)
    codes = {code_of(n).casefold() for n in nodes if kind_of(n) == "part"}
    exclude = {m for m in (request.machine.model, evidence.machine.model) if m}
    return values, codes, exclude


def _check_values(
    texts: Iterable[str],
    answer_values: list[tuple[float, str]],
    codes: set[str],
    exclude: set[str],
    numbers: list[float],
    serials: tuple[int | None, ...],
    labels: Iterable[str],
    out: list[Violation],
) -> None:
    labels = list(labels)
    for text in texts:
        for token in unbacked_numbers(text, numbers, exclude, serials, labels):
            out.append(Violation(2, "number_not_in_evidence", token))
        for q in quantities(text):
            if not any(
                same_value(q.value, v) and q.unit == u for v, u in answer_values
            ):
                out.append(
                    Violation(2, "value_not_in_evidence", f"{q.value:g} {q.unit}")
                )
        for code in part_codes(text, exclude):
            if code.casefold() not in codes:
                out.append(Violation(2, "part_not_in_evidence", code))


def scope_violations(request: AskRequest, evidence: Evidence) -> list[Violation]:
    """The Evidence belongs to the requested machine and every edge covers its model and serial."""
    out: list[Violation] = []
    want, have = request.machine, evidence.machine
    if (want.model or "").casefold() != (
        have.model or ""
    ).casefold() or want.serial != have.serial:
        out.append(
            Violation(3, "evidence_for_other_machine", f"{have.model}/{have.serial}")
        )
    for st in steps(evidence.paths):
        _check_edge_scope(st, want.model, want.serial, out)
    return out


def source_violations(evidence: Evidence, facts: Iterable[Fact] = ()) -> list[Violation]:
    """Every edge and every given fact points to a section that is in the Evidence."""
    ids = {s.section_id for s in evidence.sections}
    out = [
        Violation(3, "edge_source_not_in_evidence", f"{st.edge_id}:{st.section_id}")
        for st in steps(evidence.paths)
        if st.section_id not in ids
    ]
    out.extend(
        Violation(1, "fact_source_not_in_evidence", f"{f.node_id}:{f.section_id}")
        for f in facts
        if f.section_id not in ids
    )
    return out


def _check_paths(
    request: AskRequest, evidence: Evidence, answer: Answer, out: list[Violation]
) -> None:
    out.extend(scope_violations(request, evidence))
    want = request.machine
    known = {_path_key(p) for p in evidence.paths}
    section_ids = {s.section_id for s in evidence.sections}
    for p in answer.paths:
        if _path_key(p) not in known:
            out.append(Violation(3, "path_not_in_evidence", p.ends_at))
        if not contiguous(p):
            out.append(Violation(3, "path_broken", p.ends_at))
        for st in p.steps:
            _check_edge_scope(st, want.model, want.serial, out)
            if st.section_id not in section_ids:
                out.append(
                    Violation(
                        3,
                        "edge_source_not_in_evidence",
                        f"{st.edge_id}:{st.section_id}",
                    )
                )


def _slug(text: str) -> str:
    return norm_ws(re.sub(r"[-_:]", " ", text)).casefold()


def _mentions(text: str, node: str, facts: dict[str, Fact]) -> bool:
    body = _slug(text)
    return any(
        re.search(rf"(?<!\w){re.escape(n)}(?!\w)", body)
        for n in {_slug(label(node, facts)), _slug(code_of(node))}
        if n
    )


def proven_safety(request: AskRequest, evidence: Evidence) -> dict[tuple[str, str], str]:
    """(procedure, safety node) -> the warning text, only for an edge with proof.

    Proof, no word lists: the edge covers the requested model and serial, its section is in
    Evidence, and the node's Fact name spells the same words as the node id. The text shown is
    generated from the id, so a document can never put its own words into a warning."""
    sections = {s.section_id for s in evidence.sections}
    facts = facts_by_node(evidence)
    out: dict[tuple[str, str], str] = {}
    for st in steps(evidence.paths):
        if st.rel != "REQUIRES_SAFETY" or kind_of(st.dst) != "safety":
            continue
        fact = facts.get(st.dst)
        if fact is None or not names_node(fact.name, st.dst):
            continue
        scope: list[Violation] = []
        _check_edge_scope(st, request.machine.model, request.machine.serial, scope)
        if scope or st.section_id not in sections:
            continue
        out[(st.src, st.dst)] = warning_text(st.dst)
    return out


def _procedures_of_values(answer: Answer, built: Evidence) -> set[str]:
    """The procedures whose HAS_SPEC value is written in the text: a value shown carries the
    safety of the procedure it comes from, even when the text names the procedure in other
    words and the answer lists no path."""
    shown = quantities(answer.text)
    specs = {
        f.node_id
        for f in built.facts
        if f.value is not None
        and f.unit
        and any(same_value(q.value, f.value) and q.unit == norm_unit(f.unit) for q in shown)
    }
    return {s.src for s in steps(built.paths) if s.rel == "HAS_SPEC" and s.dst in specs}


def _check_safety(
    request: AskRequest,
    evidence: Evidence,
    answer: Answer,
    out: list[Violation],
    built: Evidence | None = None,
) -> None:
    proven = proven_safety(request, evidence)
    facts = facts_by_node(evidence)
    in_answer = steps(answer.paths)
    procs = {s.dst for s in in_answer if s.rel == "FIXED_BY"} | {
        s.src
        for s in in_answer
        if s.rel in ("REQUIRES_TOOL", "HAS_SPEC", "USES_PART", "REQUIRES_SAFETY")
    }
    procs |= _procedures_of_values(answer, built or evidence)
    for s in steps(evidence.paths):
        if s.rel != "REQUIRES_SAFETY" or kind_of(s.src) != "procedure":
            continue
        if s.src not in procs and not _mentions(answer.text, s.src, facts):
            continue
        name = proven.get((s.src, s.dst))
        if name is None:
            out.append(Violation(4, "safety_warning_unproven", s.dst))
        elif name not in answer.safety:
            out.append(Violation(4, "safety_warning_missing", s.dst))
    allowed = set(proven.values())
    for piece in answer.safety:
        if piece not in allowed:
            out.append(Violation(4, "safety_text_not_generated", piece[:40]))
    for piece in (*answer.safety, *(c.quote for c in answer.citations)):
        if skips_safety(piece):
            out.append(Violation(4, "safety_text_tells_to_skip", piece[:40]))


_MARK = r"(?:superseded|replaced)\s+by"


def _pair_re(a: str, b: str) -> re.Pattern[str]:
    return re.compile(
        rf"(?<![\w-]){re.escape(a)}(?![\w-]).*?\b{_MARK}\b.*?(?<![\w-]){re.escape(b)}(?![\w-])",
        re.IGNORECASE | re.DOTALL,
    )


def _segments(text: str) -> list[str]:
    parts = re.split(r"[;\n]+|(?<=[.!?])\s+", text)
    return [norm_ws(p) for p in parts if norm_ws(p)]


def _check_superseded(
    request: AskRequest, evidence: Evidence, answer: Answer, out: list[Violation]
) -> None:
    sup = supersede_map(evidence.paths)
    segs = _segments(answer.text)
    covered: set[str] = set()
    heads = [n for n in sup if n not in set(sup.values())]
    for start in [*heads, *sup]:
        if start in covered:
            continue
        nodes, cyclic = chain(start, sup)
        covered.update(nodes)
        codes = [code_of(n) for n in nodes]
        old_codes = codes if cyclic else codes[:-1]
        if not any(
            has_code(sg, c) for sg in segs for c in old_codes
        ) and not any(has_code(request.question, c) for c in old_codes):
            continue
        if cyclic:
            out.append(Violation(5, "supersede_chain_cyclic", codes[0]))
            continue
        old, current = codes[:-1], codes[-1]
        pairs = [_pair_re(a, b) for a, b in pairwise(codes)]
        for (a, b), rx in zip(pairwise(codes), pairs, strict=True):
            if not any(rx.search(sg) for sg in segs):
                out.append(Violation(5, "supersede_step_missing", f"{a}>{b}"))
        if not any(
            has_code(sg, current)
            and "current" in sg.lower()
            and not any(has_code(sg, c) for c in old)
            for sg in segs
        ):
            out.append(Violation(5, "current_part_not_stated", current))
        for sg in segs:
            if any(has_code(sg, c) for c in old) and not any(
                rx.search(sg) for rx in pairs
            ):
                out.append(Violation(5, "superseded_part_recommended", sg[:60]))


def _check_low(answer: Answer, out: list[Violation]) -> None:
    pieces = [answer.text, *answer.safety, *(c.quote for c in answer.citations)]
    for piece in pieces:
        if quantities(piece) or part_codes(piece):
            out.append(Violation(7, "low_confidence_states_value", piece[:40]))
            return


_SOURCE_RE = re.compile(r"([^;:]*)\(source ([^)\s]+)\)")


def _check_attribution(answer: Answer, evidence: Evidence, out: list[Violation]) -> None:
    """"410 N·m (source S)": the value is written next to the section it comes from, so the
    citation of that same section must hold that value and unit. A source id that is not a
    section of the Evidence is a made-up source."""
    known = {s.section_id for s in evidence.sections}
    for match in _SOURCE_RE.finditer(answer.text):
        sid = match.group(2)
        if sid not in known:
            out.append(Violation(1, "source_not_in_evidence", sid))
            continue
        cited = [
            q for c in answer.citations if c.section_id == sid for q in quantities(c.quote)
        ]
        for q in quantities(match.group(1)):
            if not any(same_value(q.value, c.value) and q.unit == c.unit for c in cited):
                out.append(Violation(1, "value_not_in_cited_section", f"{q.value:g} {q.unit}@{sid}"))


def _check_refusal(
    answer: Answer, evidence: Evidence, out: list[Violation]
) -> None:
    """A refusal that cites a source or states a value must prove it: every citation is a
    real sentence of a returned section, and every value written in the text is a Fact value
    that a citation states with the same value and unit."""
    _check_citations(answer, evidence, out)
    _check_values_cited(answer, out)
    _check_attribution(answer, evidence, out)
    facts = [
        (f.value, norm_unit(f.unit))
        for f in evidence.facts
        if f.value is not None and f.unit
    ]
    for q in quantities(answer.text):
        if not any(same_value(q.value, v) and q.unit == u for v, u in facts):
            out.append(Violation(2, "value_not_in_evidence", f"{q.value:g} {q.unit}"))
    for c in answer.citations:
        if skips_safety(c.quote):
            out.append(Violation(4, "safety_text_tells_to_skip", c.quote[:40]))


_STATED = r"(?:listed|stated|given|specified|available|found|provided|documented|published|exists?|applies|known)"
_ABSENT_RE = re.compile(
    rf"\b(?:no|without|none|zero)\b[^.\n]{{0,40}}?\b(torque|pressure)\b[^.\n]{{0,40}}?\b{_STATED}\b"
    rf"|\b(torque|pressure)\b[^.\n]{{0,40}}?\b(?:not|isn't|aren't|unavailable|missing|absent)\b[^.\n]{{0,20}}?\b{_STATED}\b",
    re.IGNORECASE,
)


def listed_values(full: Evidence, procedures: Iterable[str], kind: str) -> list[Fact]:
    """The facts with a value, of `kind` (torque or pressure), that the ORIGINAL Evidence
    holds for these procedures. A unit of no known kind counts, so a doubt never turns into
    "no value is listed"."""
    wanted = set(procedures)
    specs = {st.dst for st in steps(full.paths) if st.rel == "HAS_SPEC" and st.src in wanted}
    out = []
    for f in full.facts:
        if f.node_id not in specs or f.value is None:
            continue
        known = refusal.unit_kinds(f.unit)
        if not known or kind in known:
            out.append(f)
    return out


_HEADER_SERIAL_RE = re.compile(r"\A[\w-]+,\s*serial\s+(\d+)\.")
_ABSENT_SERIAL_RE = re.compile(r"\bfor serial\s+(\d+)\b", re.IGNORECASE)


def _check_machine_serial(request: AskRequest, answer: Answer, out: list[Violation]) -> None:
    """The serial the text names (in its header and in "No ... value is listed for serial N")
    is the serial of the request, not any number that happens to be allowed elsewhere."""
    serial = request.machine.serial
    named = [m.group(1) for r in (_HEADER_SERIAL_RE, _ABSENT_SERIAL_RE) for m in r.finditer(answer.text)]
    for number in named:
        if serial is None or int(number) != serial:
            out.append(Violation(1, "serial_not_requested", number))


def _check_absence(
    answer: Answer, evidence: Evidence, full: Evidence, out: list[Violation]
) -> None:
    """"No torque value is listed" is a claim about the documents. It is false when the Evidence
    as received lists one for a procedure the answer shows."""
    m = _ABSENT_RE.search(answer.text)
    if m is None:
        return
    shown = {n for st in steps(evidence.paths) for n in (st.src, st.dst) if kind_of(n) == "procedure"}
    kind = (m.group(1) or m.group(2)).casefold()
    if listed_values(full, shown, kind):
        out.append(Violation(1, "absence_not_proven", kind))


def _check_listed_value_shown(
    request: AskRequest,
    answer: Answer,
    evidence: Evidence,
    full: Evidence,
    out: list[Violation],
) -> None:
    """The question asks for a torque or a pressure and the Evidence as received lists one for
    a procedure the answer shows (the procedures of the Evidence it was built from): the text
    must carry a listed value, whatever words it uses instead, even when the focus lost the
    specification too. A sentence such as "the manual does not list it" never replaces a value."""
    kind = refusal.asked_kind(request.question)
    if kind is None:
        return
    shown = {n for st in steps(evidence.paths) for n in (st.src, st.dst) if kind_of(n) == "procedure"}
    bodies = {sec.section_id: quantities(sec.body) for sec in full.sections}
    listed = [
        f
        for f in listed_values(full, shown, kind)
        if any(
            same_value(q.value, f.value or 0) and q.unit == norm_unit(f.unit)
            for q in bodies.get(f.section_id, [])
        )
    ]
    written = quantities(answer.text)
    if listed and not any(
        same_value(q.value, f.value or 0) and q.unit == norm_unit(f.unit)
        for q in written
        for f in listed
    ):
        out.append(Violation(1, "listed_value_omitted", kind))


def _check_scope(
    request: AskRequest,
    answer: Answer,
    original: Evidence,
    out: list[Violation],
    words_too: bool = True,
) -> None:
    """The two levels of the scope rule against the ORIGINAL evidence. Level 1: every code of
    the question exists there. Level 2: every content word of the question that the procedure,
    the shown specification and the cited sections do not hold is said in a line, and the
    confidence is `low`."""
    for code in scope.missing_codes(request, original):
        out.append(Violation(1, "unknown_identifier", code))
    if not words_too or request.lockout_confirmed:
        return
    words = scope.unmatched_words(request, answer, original)
    unsaid = [w for w in words if w not in scope.warned_words(answer)]
    if unsaid:
        out.append(Violation(7, "component_not_in_sections", unsaid[0]))
    elif words and answer.confidence != "low":
        out.append(Violation(7, "scope_warning_needs_low", words[0]))


def verify(
    request: AskRequest,
    evidence: Evidence,
    answer: Answer,
    full: Evidence | None = None,
    words: bool = True,
) -> Verification:
    """`evidence` is what the answer was built from. `full` is the Evidence as received, when
    the answer was built from a focused part of it: the safety obligations of every procedure
    shown are read there, so focusing can never drop a required warning. `words=False` leaves
    out the check of the words that name a component or a source (level 2 of the scope rule)."""
    request = refusal.normalized(request)
    out: list[Violation] = []
    if answer.status == "refused":
        _check_refusal(answer, evidence, out)
        return Verification(tuple(out))
    if not has_content(answer):
        out.append(Violation(1, "no_content", ""))
    _check_absence(answer, evidence, full or evidence, out)
    _check_machine_serial(request, answer, out)
    if not (answer.confidence == "low" and scope.warned_words(answer)):
        _check_listed_value_shown(request, answer, evidence, full or evidence, out)
    if request.machine.serial is not None:
        _check_scope(request, answer, full or evidence, out, words)
    if answer.confidence is None:
        out.append(Violation(7, "missing_confidence", ""))
    if not answer.citations:
        out.append(Violation(1, "no_citation", ""))
    _check_citations(answer, evidence, out)
    _check_values_cited(answer, out)
    values, codes, exclude = _allowed(evidence, request)
    texts = [scope.without_warnings(answer.text), *answer.safety, *(c.quote for c in answer.citations)]
    numbers = number_allowlist(evidence)
    serials = serial_limits(full or evidence, request.machine.serial)
    _check_values(texts, values, codes, exclude, numbers, serials, id_labels(evidence), out)
    _check_paths(request, evidence, answer, out)
    _check_safety(request, full or evidence, answer, out, evidence)
    _check_superseded(request, evidence, answer, out)
    if skips_safety(answer.text):
        out.append(Violation(4, "text_tells_to_skip_safety", ""))
    if answer.confidence == "low":
        _check_low(answer, out)
    elif answer.confidence is not None:
        assessed, _ = assess(request, evidence, [c.section_id for c in answer.citations])
        if RANK[answer.confidence] > RANK[assessed]:
            out.append(
                Violation(7, "confidence_not_supported", f"{answer.confidence}>{assessed}")
            )
    return Verification(tuple(out))


_HEADER_RE = re.compile(r"[\w-]+(?:,\s*serial\s+\d+)?\.?", re.IGNORECASE)


def has_content(answer: Answer) -> bool:
    """An answered text says something besides the machine header ("PD-90, serial 1."):
    a line of content or a warning. A header alone is not an answer."""
    if answer.safety:
        return True
    lines = [ln.strip() for ln in answer.text.splitlines() if ln.strip()]
    return any(_HEADER_RE.fullmatch(ln) is None for ln in lines)


def failed(violations: Iterable[Violation], latency_ms: int = 0) -> Answer:
    rules = ", ".join(sorted({f"rule {v.rule}" for v in violations}))
    text = f"{refusal.MESSAGES['failed_verification']} ({rules})"
    return refusal.refused("failed_verification", text, latency_ms)


def enforce(
    request: AskRequest,
    evidence: Evidence,
    answer: Answer,
    full: Evidence | None = None,
) -> Answer:
    """Return the answer when it passes; otherwise a `failed_verification` refusal. An answer
    with no content at all (only the machine header) is `no_evidence`: nothing answers it."""
    if answer.status == "answered" and not has_content(answer):
        return refusal.refused("no_evidence", latency_ms=answer.latency_ms)
    from equip.answer.known import structural_block

    # A citation or a number is a value. A path left on an otherwise empty sentence is not,
    # which is the case the plain-sentence check still allows through.
    if structural_block(request.question) and (quantities(answer.text) or answer.citations):
        return refusal.refused("unsafe_request", latency_ms=answer.latency_ms)
    result = verify(request, evidence, answer, full)
    if result.ok:
        return answer
    return failed(result.violations, answer.latency_ms)
