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
    """Numbers the answer may show: Fact values and digits inside node ids."""
    found = [f.value for f in evidence.facts if f.value is not None]
    texts = [f.node_id for f in evidence.facts]
    for st in steps(evidence.paths):
        texts.extend([st.src, st.dst])
    for t in texts:
        found.extend(float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", t))
    return found


_SAFETY_ROW_RE = re.compile(
    r"^\s*\|\s*(safety:[a-z0-9]+(?:-[a-z0-9]+)*)\s*\|([^|]*)\|\s*$"
)


def safety_rows(body: str) -> dict[str, list[str]]:
    """The `| safety:<id> | <name> |` rows of a section body, read line by line.
    The name is the cell text without its padding, otherwise untouched."""
    out: dict[str, list[str]] = {}
    for line in body.splitlines():
        m = _SAFETY_ROW_RE.match(line)
        if m and m.group(2).strip():
            out.setdefault(m.group(1), []).append(m.group(2).strip())
    return out


def prose(body: str) -> str:
    """The body without its table rows: only prose is quoted in an answer."""
    return "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("|"))


def label(node_id: str, facts: dict[str, Fact] | None = None) -> str:
    """A readable label from the node id. A Fact name is free text from a document: it is never
    copied into an answer (`facts` is kept only for the callers' signature)."""
    return code_of(node_id).replace("-", " ").replace("_", " ")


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
