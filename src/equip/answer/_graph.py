"""Reads an Evidence's graph paths into the pieces the composer and the checks need."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from equip.schemas import Evidence, Fact, GraphPath, PathStep

ACTION_RELS = frozenset({"FIXED_BY", "HAS_SPEC", "USES_PART"})
_KIND_BY_PREFIX = {"fault": "fault_code"}


def kind_of(node_id: str) -> str:
    prefix = node_id.split(":", 1)[0]
    return _KIND_BY_PREFIX.get(prefix, prefix)


def code_of(node_id: str) -> str:
    return node_id.split(":", 1)[1] if ":" in node_id else node_id


def facts_by_node(evidence: Evidence) -> dict[str, Fact]:
    out: dict[str, Fact] = {}
    for f in evidence.facts:
        out.setdefault(f.node_id, f)
    return out


def number_allowlist(evidence: Evidence) -> list[float]:
    """Numbers the answer may show as values: the Fact values. A serial limit of an edge is
    not here: it is allowed only inside a serial phrase (see `serial_limits`)."""
    return [f.value for f in evidence.facts if f.value is not None]


def serial_limits(evidence: Evidence, *serials: int | None) -> tuple[int, ...]:
    """The serial numbers of the graph: edge limits and the machine serials. They justify a
    serial phrase ("before serial 5000") and nothing else."""
    found: set[int] = {s for s in serials if s is not None}
    if evidence.machine.serial is not None:
        found.add(evidence.machine.serial)
    for st in steps(evidence.paths):
        found.add(st.serial_from)
        if st.serial_to is not None:
            found.add(st.serial_to)
    return tuple(sorted(found))


def id_labels(evidence: Evidence) -> list[str]:
    """The labels the composer spells from node ids. Their digits (`before 5000`) come from
    the id, so they are allowed only as that exact label."""
    nodes = {f.node_id for f in evidence.facts}
    for st in steps(evidence.paths):
        nodes.update((st.src, st.dst))
    out = []
    for n in nodes:
        for text in (label(n), sentence_case(label(n)), warning_text(n)):
            if any(c.isdigit() for c in text) and any(c.isalpha() for c in text):
                out.append(text.rstrip("."))
    return out


_MODEL_WORD = re.compile(r"^([A-Za-z]{2})(\d{2,3})$")


def _model_word(word: str) -> str:
    m = _MODEL_WORD.match(word)
    return f"{m.group(1).upper()}-{m.group(2)}" if m else word


def _id_words(node_id: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", code_of(node_id).casefold())


def names_node(name: str, node_id: str) -> bool:
    """A Fact name corresponds to its node when it spells the same words as the node id."""
    return re.findall(r"[a-z0-9]+", name.casefold()) == _id_words(node_id)


def warning_text(node_id: str) -> str:
    """The warning shown for a safety node. Built from the node id, never from free text."""
    return f"Safety: {' '.join(_id_words(node_id))}."


def label(node_id: str, facts: dict[str, Fact] | None = None) -> str:
    """A readable label from the node id. A Fact name is free text from a document: it is never
    copied into an answer (`facts` is kept only for the callers' signature)."""
    words = code_of(node_id).replace("-", " ").replace("_", " ").split(" ")
    return " ".join(_model_word(w) for w in words)


def sentence_case(text: str) -> str:
    """Capitalise the first letter only, so a model code such as PX-210 keeps its case."""
    first = text.split(" ", 1)[0]
    return text if first[:1].isupper() else text[:1].upper() + text[1:]


def steps(paths: list[GraphPath]) -> list[PathStep]:
    return [s for p in paths for s in p.steps]


def contiguous(path: GraphPath) -> bool:
    if not path.steps:
        return False
    for a, b in zip(path.steps, path.steps[1:], strict=False):
        if a.dst != b.src:
            return False
    return path.steps[-1].dst == path.ends_at


def supersede_map(paths: list[GraphPath]) -> dict[str, str]:
    return {s.src: s.dst for s in steps(paths) if s.rel == "SUPERSEDED_BY"}


def chain(start: str, sup: dict[str, str]) -> tuple[list[str], bool]:
    """Follow SUPERSEDED_BY from start. Returns (nodes, cyclic). Never loops."""
    seen = [start]
    cur = start
    while cur in sup:
        nxt = sup[cur]
        if nxt in seen:
            return seen, True
        seen.append(nxt)
        cur = nxt
    return seen, False


@dataclass
class Block:
    node: str
    causes: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    specs: list[str] = field(default_factory=list)
    parts: list[str] = field(default_factory=list)
    safety: list[str] = field(default_factory=list)


@dataclass
class Analysis:
    faults: list[str]
    causes: list[str]
    blocks: dict[str, Block]
    sup: dict[str, str]


def _add(items: list[str], value: str) -> None:
    if value not in items:
        items.append(value)


def analyze(evidence: Evidence) -> Analysis:
    faults: list[str] = []
    causes: list[str] = []
    blocks: dict[str, Block] = {}
    cause_of: dict[str, str] = {}
    for st in steps(evidence.paths):
        if st.rel == "INDICATES":
            if kind_of(st.src) in ("fault_code", "symptom"):
                _add(faults, st.src)
            if kind_of(st.dst) == "cause":
                _add(causes, st.dst)
        elif st.rel == "FIXED_BY":
            if kind_of(st.src) == "cause":
                _add(causes, st.src)
                cause_of[st.dst] = st.src
            blocks.setdefault(st.dst, Block(st.dst))
    for proc, cause in cause_of.items():
        _add(blocks[proc].causes, cause)
    for st in steps(evidence.paths):
        if st.rel in ("REQUIRES_TOOL", "HAS_SPEC", "USES_PART", "REQUIRES_SAFETY"):
            block = blocks.setdefault(st.src, Block(st.src))
            target = {
                "REQUIRES_TOOL": block.tools,
                "HAS_SPEC": block.specs,
                "USES_PART": block.parts,
                "REQUIRES_SAFETY": block.safety,
            }[st.rel]
            _add(target, st.dst)
    return Analysis(faults, causes, blocks, supersede_map(evidence.paths))
