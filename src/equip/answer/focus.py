"""Focus: narrow the Evidence to what the question is about, before anything is composed.

The retrieval block starts from every node of every section it finds and can return dozens of
paths. Answering all of them mixes other parts' values into the answer and lets an unrelated
conflict block it. The focus keeps whole original paths only (never a rewritten one), by these
rules, in this order:

1. The question cites a fault code or a symptom: only the paths that leave it.
2. The question cites a part code: only the paths that touch that part's replacement chain.
3. Neither: only the procedures whose id or whose spec id shares the most content words with
   the question, and only if they cover at least half of them (rounded up). Else: no evidence.

Identity is always the node id. A free `Fact.name` is never read here.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from equip.answer._graph import chain, code_of, kind_of, steps, supersede_map
from equip.answer._text import PART_CODE_RE
from equip.answer.refusal import DEFAULT_KNOWN_MODELS
from equip.schemas import AskRequest, Evidence, GraphPath

_STOP = frozenset(
    ["a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from", "get", "give", "has", "have", "how", "i", "if", "in", "is", "it", "its", "me", "my", "of", "on", "or", "please", "should", "show", "tell", "that", "the", "this", "to", "up", "use", "was", "we", "what", "when", "where", "which", "who", "why", "will", "with", "would", "you", "your", "about", "after", "before", "into", "than", "then", "there", "these", "those", "need", "needs", "look", "lookup", "follow", "find", "not", "no", "never", "don", "t"]
)
# Words that name the kind of answer asked for, not the thing asked about.
_KIND_OF_ANSWER = frozenset(
    ["torque", "pressure", "tool", "tools", "part", "parts", "value", "values", "spec", "specs", "specified", "specification", "specifications", "listed", "list", "applies", "apply", "rated", "required", "kit", "current", "serial", "machine", "excavator", "loader", "tractor", "number"]
)
_WORD_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class Focus:
    evidence: Evidence
    starts: tuple[str, ...] = ()
    chain: tuple[str, ...] = ()
    reason: str = ""
    dropped_paths: int = field(default=0, compare=False)

    @property
    def empty(self) -> bool:
        return not self.evidence.paths and self.reason == "no_match"


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _words(text: str) -> set[str]:
    return {_stem(w) for w in _WORD_RE.findall(text.casefold()) if len(w) > 1}


_SERIAL_PHRASE_RE = re.compile(
    r"\bserials?(?:\s+(?:number|no\.?|#))?\s*[:#]?\s*\d+\b", re.IGNORECASE
)


def _model_re(models: Iterable[str]) -> re.Pattern[str] | None:
    """Each model as written with or without a hyphen or space: PD-90, PD90, pd 90.
    The whole token only: PD-90 never eats the start of the part code PD-9001."""
    forms = []
    for model in sorted({m for m in models if m}, key=len, reverse=True):
        m = re.fullmatch(r"([A-Za-z]+)[\s-]*(\d+)", model.strip())
        forms.append(
            rf"{re.escape(m.group(1))}[\s-]?{re.escape(m.group(2))}" if m else re.escape(model)
        )
    if not forms:
        return None
    return re.compile(rf"(?<![\w-])(?:{'|'.join(forms)})(?![\w-])", re.IGNORECASE)


# The name of the source a question points at ("in the service manual", "per the systems
# manual"): it says where to look, not what to look for. Only the whole phrase is taken out:
# a preposition or "the", then source qualifiers, then the kind of document. "service" or
# "systems" alone stay content words (service-injectors, service-cooling-pack).
_SOURCE_QUALIFIER = (
    r"(?:service|systems?|shop|workshop|repair|technical|maintenance|parts|operators?|"
    r"dealer|public|internal|factory|field|oem|revision\s+[a-z]|rev\.?\s*[a-z])"
)
_SOURCE_KIND = r"(?:manuals?|bulletins?|handbooks?|guides?|catal(?:og|ogue)s?)"
_SOURCE_PHRASE_RE = re.compile(
    rf"\b(?:(?:in|from|per|under|by|on|of|according\s+to|as\s+(?:per|in))\s+(?:the\s+)?"
    rf"|the\s+(?=(?:{_SOURCE_QUALIFIER}[\s,]+)+{_SOURCE_KIND}\b))"
    rf"(?:{_SOURCE_QUALIFIER}[\s,]+)*{_SOURCE_KIND}\b",
    re.IGNORECASE,
)


def _without_machine(question: str, models: Iterable[str]) -> str:
    """The question with the machine model, the serial number and the name of the source
    taken out. They say which machine and where, not which procedure, so they must not count
    as content words. Part codes, fault codes and every other number stay."""
    pattern = _model_re(models)
    text = pattern.sub(" ", question) if pattern else question
    text = _SERIAL_PHRASE_RE.sub(" ", text)
    return _SOURCE_PHRASE_RE.sub(" ", text)


def _question_words(question: str, models: Iterable[str] = ()) -> set[str]:
    text = _without_machine(question, models)
    return {w for w in _words(text) if w not in _STOP and w not in _KIND_OF_ANSWER}


def _nodes(evidence: Evidence) -> set[str]:
    return {n for s in steps(evidence.paths) for n in (s.src, s.dst)}


def cited_starts(question: str, evidence: Evidence) -> tuple[str, ...]:
    """Fault-code and symptom nodes of the Evidence that the question cites, by node id."""
    tokens = {t.casefold() for t in re.findall(r"[A-Za-z]\d{2,4}\b", question)}
    qwords = _words(question)
    found: list[str] = []
    for node in sorted(_nodes(evidence)):
        kind = kind_of(node)
        code = code_of(node)
        if kind == "fault_code" and code.casefold() in tokens:
            found.append(node)
        elif kind == "symptom":
            sw = _words(code.replace("-", " ").replace("_", " "))
            if sw and sw <= qwords:
                found.append(node)
    return tuple(found)


def cited_chain(question: str, evidence: Evidence) -> tuple[str, ...]:
    """Every node of the replacement chains of the part codes the question cites."""
    codes = {c.casefold() for c in PART_CODE_RE.findall(question.upper())}
    if not codes:
        return ()
    sup = supersede_map(evidence.paths)
    nodes = _nodes(evidence)
    wanted: list[str] = []
    for node in sorted(nodes):
        if kind_of(node) != "part" or code_of(node).casefold() not in codes:
            continue
        heads = [n for n in sup if n not in set(sup.values())]
        for start in [*heads, node]:
            members, _ = chain(start, sup)
            if node in members:
                wanted.extend(members)
    return tuple(dict.fromkeys(wanted))


def cites_failure(question: str, evidence: Evidence) -> bool:
    return bool(cited_starts(question, evidence))


def _with_safety(kept: list[GraphPath], everything: list[GraphPath]) -> list[GraphPath]:
    """Add the original paths that carry a REQUIRES_SAFETY edge of a procedure that is kept.
    Without them a procedure would be shown with its warning dropped. A path is added only
    when it ends at the safety edge and every edge before it is already kept, so it brings
    no new content besides the warning."""
    procedures = {
        n
        for p in kept
        for s in p.steps
        for n in (s.src, s.dst)
        if kind_of(n) == "procedure"
    }
    have = {s.edge_id for p in kept for s in p.steps}
    out = list(kept)
    for p in everything:
        if p in out or not p.steps:
            continue
        last = p.steps[-1]
        if (
            last.rel == "REQUIRES_SAFETY"
            and last.src in procedures
            and all(s.edge_id in have for s in p.steps[:-1])
        ):
            out.append(p)
    return out


def _keep(evidence: Evidence, paths: list[GraphPath]) -> Evidence:
    nodes = {n for p in paths for s in p.steps for n in (s.src, s.dst)}
    facts = [f for f in evidence.facts if f.node_id in nodes]
    return evidence.model_copy(update={"paths": paths, "facts": facts})


def _procedure_scores(
    evidence: Evidence, qwords: set[str]
) -> dict[str, int]:
    specs: dict[str, set[str]] = {}
    procs: set[str] = set()
    for s in steps(evidence.paths):
        if kind_of(s.src) == "procedure":
            procs.add(s.src)
        if kind_of(s.dst) == "procedure":
            procs.add(s.dst)
        if s.rel == "HAS_SPEC":
            specs.setdefault(s.src, set()).add(s.dst)
    out: dict[str, int] = {}
    for p in procs:
        ids = [p, *sorted(specs.get(p, ()))]
        out[p] = max(len(_words(code_of(i).replace("-", " ").replace("_", " ")) & qwords) for i in ids)
    return out


def focus(request: AskRequest, evidence: Evidence) -> Focus:
    """The Evidence the answer is built from. Text-only Evidence (no path) is left alone."""
    if not evidence.paths:
        return Focus(evidence, reason="text_only")
    q = request.question
    paths = list(evidence.paths)
    starts = cited_starts(q, evidence)
    reason = "all"
    if starts:
        paths = [p for p in paths if p.steps and p.steps[0].src in starts]
        reason = "fault_or_symptom"
    members = cited_chain(q, evidence)
    if members:
        touching = set(members)
        paths = [p for p in paths if any(s.src in touching or s.dst in touching for s in p.steps)]
        reason = "part_chain"
    if not starts and not members:
        known = {*DEFAULT_KNOWN_MODELS, request.machine.model or "", evidence.machine.model or ""}
        qwords = _question_words(q, known)
        scores = _procedure_scores(evidence, qwords)
        if scores:
            best = max(scores.values())
            # The procedure must cover at least half of the content words of the question
            # (rounded up). One shared word such as "swing" is not enough.
            if best == 0 or best < -(-len(qwords) // 2):
                paths = []
            else:
                keep = {p for p, v in scores.items() if v == best}
                paths = [
                    p
                    for p in paths
                    if any(s.src in keep or s.dst in keep for s in p.steps)
                ]
            reason = "procedure_words"
    if not paths:
        return Focus(_keep(evidence, []), starts, members, "no_match", len(evidence.paths))
    kept = _with_safety(paths, list(evidence.paths))
    return Focus(
        _keep(evidence, kept), starts, members, reason, len(evidence.paths) - len(kept)
    )
