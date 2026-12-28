"""Refusals: decide before composing, and build the refused Answer."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from equip.answer._graph import code_of, facts_by_node, steps
from equip.answer._text import fmt_value, norm_unit, same_value, skips_safety
from equip.schemas import Answer, AskRequest, Evidence, Fact, RefusalReason

DEFAULT_KNOWN_MODELS = frozenset({"PX-210", "PL-150", "PD-90"})

_DOMAIN_RE = re.compile(
    r"\b(torque|bolt|screw|nut|fault|error|alarm|code|part|parts|replace|replacement|seal|pump|"
    r"motor|hydraulic|engine|filter|valve|hose|cylinder|boom|track|swing|pressure|leak|"
    r"service|repair|maintenance|manual|bulletin|procedure|tool|serial|machine|excavator|"
    r"loader|dozer|tractor|gear|brake|coolant|oil|fuel|battery|sensor|spec|specification|"
    r"lockout|safety|fix|diagnos\w*|broken|noise|overheat\w*|stall\w*|PX-\d+|PL-\d+|PD-\d+|"
    # Words of the manuals themselves (procedures, specs, tools of the corpus). A whole word
    # only: `shim` matches, `shimmer` does not.
    r"linkages?|bushings?|sprockets?|accumulators?|spools?|slew|shims?|injectors?|relief|"
    r"suction|bleed(?:s|ing)?|recharg(?:e|es|ed|ing)|reseal(?:s|ed|ing)?|cooling|bearings?|discs?)\b",
    re.IGNORECASE,
)
_VALUE_QUESTION_RE = re.compile(
    r"\b(torque|tighten\w*|pressure|spec|specification|capacity|part|parts|part number|"
    r"replacement|replace|which seal|which filter|how much|what value)\b",
    re.IGNORECASE,
)

MESSAGES: dict[str, str] = {
    "missing_model": "Which machine model is this? The right answer depends on the model, so I need it first.",
    "missing_serial": "What is the serial number? The right value changes with the serial range, so I need it first.",
    "unknown_machine": "I have no documents for that machine model, so I will not guess.",
    "no_evidence": "I found nothing in the documents or the graph that answers this for this machine.",
    "out_of_scope": "This question is outside what I can answer: heavy equipment service information.",
    "conflicting_sources": "Two current sources disagree, and I will not pick one.",
    "unsafe_request": "I will not help skip a safety step. Follow the lockout and safety procedure in the manual.",
    "failed_verification": "I cannot give this answer: it failed an automatic check against the sources.",
}


@dataclass(frozen=True)
class Decision:
    reason: RefusalReason
    detail: str = ""
    facts: list[Fact] = field(default_factory=list)
    procedures: dict[str, str] = field(default_factory=dict)


def is_out_of_scope(question: str) -> bool:
    return _DOMAIN_RE.search(question) is None


def asks_for_value(question: str) -> bool:
    return _VALUE_QUESTION_RE.search(question) is not None


_NOISE = frozenset(
    ["the", "in", "from", "per", "see", "according", "to", "of", "for", "a", "an", "and", "manual", "bulletin", "guide", "handbook", "document", "catalog", "catalogue", "service", "systems", "system", "section", "rev", "revision", "current", "old", "new"]
)


def _words(text: str, model: str | None) -> frozenset[str]:
    """The words that say which component this is: no source words, no model, no revision."""
    drop = set(_NOISE)
    if model:
        drop.update(re.findall(r"[a-z0-9]+", model.casefold()))
        drop.add(re.sub(r"[^a-z0-9]", "", model.casefold()))
    return frozenset(
        w
        for w in re.findall(r"[a-z0-9]+", text.casefold())
        if w not in drop and not w.isdigit() and len(w) > 1
    )


def _same_quantity(a: Fact, b: Fact, model: str | None) -> bool:
    """Two specs are the same component when their node ids name the same words. The id is
    structure; a `Fact.name` is free text and never decides. `guard bolt` and `bolt` stay
    different components. When an id carries no word at all (`spec:11`), the identity is
    unknown: the two specs count as the same component, so differing values are refused
    instead of being released on the strength of a name."""
    ia, ib = _words(code_of(a.node_id), model), _words(code_of(b.node_id), model)
    if ia and ib:
        return ia == ib
    return True


def find_conflicts(evidence: Evidence) -> list[Fact]:
    """Facts from different sections that disagree: same node with two values, or one
    procedure with two same-named specs of different value."""
    facts = evidence.facts
    clash: list[Fact] = []
    by_node: dict[str, list[Fact]] = {}
    for f in facts:
        if f.value is not None:
            by_node.setdefault(f.node_id, []).append(f)
    for group in by_node.values():
        if any(not same_value(group[0].value or 0, g.value or 0) for g in group[1:]):
            clash.extend(group)
    nodes = facts_by_node(evidence)
    spec_by_src: dict[str, list[Fact]] = {}
    for st in steps(evidence.paths):
        spec = nodes.get(st.dst)
        if st.rel == "HAS_SPEC" and spec is not None and spec.value is not None:
            spec_by_src.setdefault(st.src, []).append(spec)
    for group in spec_by_src.values():
        for i, a in enumerate(group):
            for b in group[i + 1 :]:
                if (
                    a.node_id != b.node_id
                    and _same_quantity(a, b, evidence.machine.model)
                    and norm_unit(a.unit) == norm_unit(b.unit)
                    and not same_value(a.value or 0, b.value or 0)
                ):
                    clash.extend([a, b])
    unique: dict[tuple[str, str, float | None], Fact] = {}
    for f in clash:
        unique.setdefault((f.node_id, f.section_id, f.value), f)
    return list(unique.values())


def precheck(
    request: AskRequest,
    evidence: Evidence,
    known_models: frozenset[str] | None = DEFAULT_KNOWN_MODELS,
) -> Decision | None:
    q = request.question
    machine = request.machine
    if skips_safety(q):
        return Decision("unsafe_request")
    if is_out_of_scope(q):
        return Decision("out_of_scope")
    if not machine.model:
        return Decision("missing_model")
    if known_models is not None and machine.model.casefold() not in {
        m.casefold() for m in known_models
    }:
        return Decision("unknown_machine")
    if machine.serial is None and (
        evidence.route != "lookup" or evidence.facts or asks_for_value(q)
    ):
        return Decision("missing_serial")
    conflict = find_conflicts(evidence)
    if conflict:
        return Decision(
            "conflicting_sources",
            facts=conflict,
            procedures=_procedures(conflict, evidence),
        )
    if not (evidence.sections or evidence.paths or evidence.facts):
        return Decision("no_evidence")
    return None


def _procedures(facts: list[Fact], evidence: Evidence) -> dict[str, str]:
    """Node id of each conflicting fact -> the procedure it belongs to, from the graph ids."""
    wanted = {f.node_id for f in facts}
    return {
        st.dst: code_of(st.src)
        for st in steps(evidence.paths)
        if st.rel == "HAS_SPEC" and st.dst in wanted
    }


def _cover_sections(facts: list[Fact], limit: int = 6) -> list[Fact]:
    """Up to `limit` facts, one per distinct section first, so every section that disagrees
    is cited."""
    first: dict[str, Fact] = {}
    for f in facts:
        first.setdefault(f.section_id or "", f)
    chosen = list(first.values())[:limit]
    for f in facts:
        if len(chosen) >= limit:
            break
        if f not in chosen:
            chosen.append(f)
    return chosen


def shown_facts(facts: list[Fact]) -> list[Fact]:
    """The facts a conflict refusal states, one per disagreeing section first."""
    return _cover_sections(facts)


def conflict_text(
    facts: list[Fact],
    procedures: dict[str, str] | None = None,
    with_values: bool = True,
) -> str:
    """Only ids and numbers: procedure id, value, unit, section id. A free name from a
    document is never copied into the refusal. Without proof of every value
    (`with_values=False`) no number is stated at all."""
    if not with_values:
        sections = ", ".join(dict.fromkeys(f.section_id for f in _cover_sections(facts)))
        return (
            MESSAGES["conflicting_sources"]
            + " The cited sections do not let me show their values, so I state none. "
            + f"Sources: {sections}."
        )
    procs = procedures or {}
    parts = []
    for f in _cover_sections(facts):
        value = (
            f"{fmt_value(f.value)} {f.unit}".strip()
            if f.value is not None
            else "no value"
        )
        what = procs.get(f.node_id) or code_of(f.node_id)
        parts.append(f"{what}: {value} (source {f.section_id})")
    return MESSAGES["conflicting_sources"] + " " + "; ".join(parts) + "."


def refused(
    reason: RefusalReason, text: str | None = None, latency_ms: int = 0
) -> Answer:
    return Answer(
        status="refused",
        text=(text or MESSAGES[reason])[:1500],
        refusal=reason,
        composer="template",
        latency_ms=latency_ms,
    )


def from_decision(
    decision: Decision, latency_ms: int = 0, with_values: bool = True
) -> Answer:
    if decision.reason == "conflicting_sources" and decision.facts:
        return refused(
            decision.reason,
            conflict_text(decision.facts, decision.procedures, with_values),
            latency_ms,
        )
    return refused(decision.reason, None, latency_ms)


__all__ = [
    "DEFAULT_KNOWN_MODELS",
    "Decision",
    "code_of",
    "from_decision",
    "precheck",
    "refused",
]
