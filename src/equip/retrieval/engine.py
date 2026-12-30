"""Retrieve from a scoped snapshot. Both adapters apply access before ranking."""

from collections.abc import Callable
from dataclasses import dataclass, field

from equip.retrieval.fuse import fuse
from equip.retrieval.graph import walk
from equip.retrieval.normalize import matches
from equip.retrieval.route import asks_lockout_reason, route
from equip.retrieval.spec_terms import NATIVE_UNIT, VALUE_WORD, label_terms, match_terms
from equip.retrieval.subject import (
    component_text,
    direct_subject,
    fastener_owners,
    lookup_clause,
    requested_pin,
)
from equip.retrieval.text import keyword
from equip.schemas import AskRequest, Evidence, Fact, GraphPath, PathStep, SectionHit


@dataclass
class Node:
    kind: str
    name: str
    aliases: tuple[str, ...]
    value: float | None
    unit: str | None


@dataclass
class Snapshot:
    sections: dict[str, SectionHit] = field(default_factory=dict)
    edges: list[PathStep] = field(default_factory=list)
    nodes: dict[str, Node] = field(default_factory=dict)
    repairs: dict[str, int] = field(default_factory=dict)


def _spec_origins(request: AskRequest, data: Snapshot) -> list[str]:
    """Find candidate procedures in the scoped graph, even outside the first five text hits."""
    if not (VALUE_WORD.search(request.question) or NATIVE_UNIT.search(request.question)):
        return []
    terms = label_terms(lookup_clause(request.question))
    scores: dict[str, int] = {}
    for edge in data.edges:
        if edge.rel != "HAS_SPEC":
            continue
        section = data.sections[edge.section_id]
        # Restrict candidate terms to the documented subject of this exact edge.
        label = label_terms(section.heading) | label_terms(edge.src.partition(":")[2])
        label -= label_terms(request.machine.model or "")
        score = len(match_terms(terms, label))
        if score and (score >= 2 or not (terms & label) <= {"bolt", "nut", "screw", "stud", "fastener"}):
            scores[edge.src] = max(score, scores.get(edge.src, 0))
    best = max(scores.values(), default=0)
    return sorted(node for node, score in scores.items() if score == best)


def retrieve(
    request: AskRequest,
    data: Snapshot,
    budget: int,
    vector: list[str] | None = None,
    expand: Callable[[list[str]], tuple[list[list[PathStep]], bool]] | None = None,
    keyword_ranks: list[str] | None = None,
) -> Evidence:
    pin = requested_pin(request.question, request.machine.model or "")
    if pin:
        # A component (e.g. a bucket pin) being mentioned elsewhere in the
        # manual does not establish a measured specification for that component.
        titles = (
            label_terms(data.sections[e.section_id].heading)
            for e in data.edges if e.rel == "HAS_SPEC"
        )
        if not any(pin <= title for title in titles):
            return Evidence(route=route(request.question, set()), machine=request.machine,
                            sections=[], paths=[], facts=[], truncated=False)
    owners = fastener_owners(request.question)
    if owners:
        # A generic bolt is not evidence about its owner. Check complete names
        # against this machine, serial and clearance before any graph expansion.
        labels = [label_terms(s.heading + " " + s.body) for s in data.sections.values()]
        labels.extend(label_terms(n.name) for n in data.nodes.values())
        if any(not any(owner <= label for label in labels) for owner in owners):
            return Evidence(route=route(request.question, set()), machine=request.machine,
                            sections=[], paths=[], facts=[], truncated=False)
    subject = direct_subject(component_text(lookup_clause(request.question), request.machine.model or ""))
    if len(subject) >= 3:
        # Generic fasteners and two correct words in a longer name still do
        # not identify an undocumented variant, guard or cover.
        titles = (label_terms(section.heading) for section in data.sections.values())
        names = (label_terms(node.name) for node in data.nodes.values())
        if not any(subject <= label for label in titles) and not any(subject <= label for label in names):
            return Evidence(route=route(request.question, set()), machine=request.machine,
                            sections=[], paths=[], facts=[], truncated=False)
    direct = [
        k
        for k, n in data.nodes.items()
        if matches(request.question, (k.split(":", 1)[-1], n.name, *n.aliases))
    ]
    selected = route(request.question, {data.nodes[k].kind for k in direct})
    ranked = (
        []
        if request.mode == "graph"
        else fuse(
            data.sections,
            keyword(request.question, data.sections) if keyword_ranks is None else keyword_ranks,
            vector or [],
        )
    )
    hits = {s.section_id: s for s in ranked}
    evidence = Evidence(
        route=selected, machine=request.machine, sections=[], paths=[], facts=[], truncated=False
    )
    if request.mode != "text" and selected != "lookup":
        cited_parts = {k for k in direct if data.nodes[k].kind == "part"}
        # A part has no outgoing edge. The procedure that uses it is the start.
        part_origins = sorted(
            {e.src for e in data.edges if e.rel == "USES_PART" and e.dst in cited_parts}
        )
        # An explicit part already identifies its procedures through USES_PART.
        extra_origins = _spec_origins(request, data) if selected != "parts" else []
        seeds = list(
            dict.fromkeys(
                [
                    *sorted(direct),
                    *extra_origins,
                    *(k for e in data.edges if e.section_id in hits for k in (e.src, e.dst)),
                    *part_origins,
                ]
            )
        )
        paths, evidence.truncated = expand(seeds) if expand else walk(seeds, data.edges, budget)
        if asks_lockout_reason(request.question) and not any(
            step.rel == "REQUIRES_SAFETY" for path in paths for step in path
        ):
            # Why a lockout is required: start from the procedures that require one.
            origins = sorted({e.src for e in data.edges if e.rel == "REQUIRES_SAFETY"})
            seeds = list(dict.fromkeys([*seeds, *origins]))
            paths, evidence.truncated = expand(seeds) if expand else walk(seeds, data.edges, budget)
        paths.sort(
            key=lambda path: (
                -max(
                    (data.repairs.get(step.dst, 0) for step in path if step.rel == "INDICATES"),
                    default=0,
                )
            )
        )
        facts: dict[tuple[str, str], Fact] = {}
        for path in paths:
            evidence.paths.append(GraphPath(steps=path, ends_at=path[-1].dst))
            edge = path[-1]
            for step in path:
                hit = hits.setdefault(
                    step.section_id, data.sections[step.section_id].model_copy(deep=True)
                )
                if "graph" not in hit.found_by:
                    hit.found_by.append("graph")
            for key in (edge.src, edge.dst):
                n = data.nodes[key]
                facts[key, edge.section_id] = Fact(
                    node_id=key,
                    kind=n.kind,
                    name=n.name,
                    value=n.value,
                    unit=n.unit,
                    section_id=edge.section_id,
                )
        evidence.facts = list(facts.values())
        evidence.verified_repairs = {
            k: v for k, v in data.repairs.items() if any(f.node_id == k for f in evidence.facts)
        }
    evidence.sections = list(hits.values())
    return evidence
