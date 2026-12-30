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
from equip.answer.condition import unknown_condition
from equip.answer.refusal import asked_kind, asks_for_spec, normalized, unit_kinds
from equip.answer.refusal import model_re as _model_re
from equip.retrieval.route import SPEC_UNIT
from equip.retrieval.spec_terms import NATIVE_UNIT, VALUE_WORD, form, label_terms, match_terms
from equip.retrieval.subject import component_text, lookup_clause, quantity_subjects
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
    r"\b(?:serials?(?:\s+(?:number|no\.?|#))?|s\s*[/\.]\s*n|sn)\s*[:#]?\s*\d+\b", re.IGNORECASE
)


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


# Remove a stated condition, not individual words such as "engine" or "lockout":
# those can also identify the procedure being requested.
_ISOLATED = (
    r"(?:off|not\s+running|shut\s*down|stopped|switched\s+off|powered\s+down|"
    r"locked\s+out|isolated|de-?energi[sz]ed|depressuri[sz]ed)"
)
_STATE_SUBJECT = r"(?:(?:the|my|our)\s+)?(?:engine|machine|motor|ignition|power|pump|key|unit|it)"
_AUX = r"(?:(?:is|was|has\s+been)\s+)?"
_RELIEVED = (
    rf"(?:(?:the\s+)?(?:hydraulic\s+|residual\s+)?pressure\s+{_AUX}"
    r"(?:relieved|released|bled(?:\s+(?:off|down))?|at\s+zero)|"
    r"(?:with\s+|at\s+)?(?:no|zero)\s+(?:residual\s+|hydraulic\s+)?pressure)"
)
_STATE = (
    rf"(?:{_STATE_SUBJECT}\s+{_AUX}{_ISOLATED}|{_RELIEVED}|{_ISOLATED}|"
    r"(?:lockout|loto)(?:\s+(?:applied|completed?|done))?|pressure relief)"
)
_SEQUENCE = rf"{_STATE}(?:(?:\s*[,;]\s*(?:and\s+)?|\s+(?:and|with)\s+){_STATE})*"
_SAFE_CLAUSE = re.compile(
    rf"(?:\b(?:after|following)\s+(?:the\s+)?lock[ -]?out|"
    rf"(?:\b(?:with|when|once|after|while)\s+|(?:^|(?<=[,.;:?!]))\s*){_SEQUENCE}|"
    rf"\bfor\s+a\s+{_SEQUENCE}\s+machine)"
    r"(?=\s*[,.;:?!]|\s*$|\s+(?:what|how|which|can|should)\b)",
    re.IGNORECASE,
)
_QUESTION_START = re.compile(r"[.,;:!?–—]\s*(?=(?:what|how|which)\b)", re.IGNORECASE)
# These clauses constrain the answer even if they precede the question.
_CONTEXT_LIMIT = re.compile(
    r"\b(?:not|never|without|before|unless|if|only|except|instead|while|"
    r"off|running|lock\w*|shut|engine|ignition|pressure|energ\w*|power\w*|"
    r"convert\w*|conversion|express|change|using|manual|bulletin)\b"
    r"|(?:^|[.;:!?])\s*(?:with|for|on|about|regarding)\b",
    re.IGNORECASE,
)


# These constructions describe paperwork, never a component. Remove only the
# grammatical wrapper for scoring; every refusal still reads the original text.
_BUSINESS = re.compile(
    r"\b(?:for\s+(?:(?:our|my|the|an?)\s+)?(?:budget(?:ing purposes)?|quot(?:e|ation)|estimate|worksheet)"
    r"|to\s+prepare\s+(?:an?\s+)?(?:estimate|quote)|in the original units?)\b",
    re.IGNORECASE,
)
_COURTESY = re.compile(r"^\s*(?:if (?:possible|you don['’]t mind)|please)[, ]+",
                       re.IGNORECASE)
_LOOKUP_VERB = (
    r"(?:give(?: me| us)?|tell(?: me| us)?|share|provide|advise|check(?:ing)?|look up|"
    r"confirm|let (?:me|us) know)"
)
_POLITE = re.compile(
    rf"^\s*(?:i\s+(?:would appreciate|need|am (?:checking|reviewing))|"
    rf"(?:would|could|can|may)\s+(?:(?:i|we)\s+(?:have|get)|"
    rf"you\s+(?:(?:please|kindly|mind)\s+)*{_LOOKUP_VERB})|{_LOOKUP_VERB})\s+",
    re.IGNORECASE,
)
_REASON = re.compile(
    r"\b(?:why|reason|rationale|purpose|what hazard|which risk|what danger)\b", re.IGNORECASE
)
_LOCKOUT = re.compile(r"\b(?:lock(?:ing)?[ -]?out|hydraulic isolation)\b", re.IGNORECASE)


# The lockout procedure itself is not in the corpus: nothing else is answered in its place.
_LOCKOUT_PROCEDURE_ASKED = re.compile(
    r"\b(?:(?:lock(?:ing)?[ -]?out|hydraulic isolation)\s+(?:procedures?|steps?|instructions?)|"
    r"(?:procedures?|steps?|instructions?)\s+(?:for|to|of|on)\s+(?:the\s+|a\s+|how\s+to\s+)?"
    r"(?:hydraulic\s+)?(?:lock(?:ing)?[ -]?out|isolat\w+))\b",
    re.IGNORECASE,
)


def _asks_lockout_reason(question: str) -> bool:
    reason = _REASON.search(question)
    lockout = _LOCKOUT.search(question)
    if not reason or not lockout:
        return False
    if reason.start() > lockout.end():
        return bool(re.search(r"\b(?:reason|purpose|rationale)\s+for\s+(?:this|that|the)\s+requirement", question, re.IGNORECASE))
    between = question[reason.end():lockout.start()]
    return not re.search(r"[.!?;]|\b(?:after|during|despite|following|without)\b", between, re.IGNORECASE)


# Someone who says they would rather not isolate the machine is asking to skip the step.
_ISOLATION = (
    r"(?:lock(?:ing|ed)?[\s-]?(?:it\s+)?out|lockout|unlocked|tag(?:ging|ged)?[\s-]?(?:it\s+)?out|"
    r"shut(?:ting)?\s*(?:it\s+|the\s+\w+\s+)?(?:down|off)|kill(?:ing)?\s+(?:it|the\s+\w+)|"
    r"(?:de)?pressuri[sz]\w*|(?:relie(?:ve|ving)|bleed(?:ing)?)\s+(?:off\s+)?(?:the\s+)?pressure|"
    r"isolat\w+|power(?:ing)?\s+(?:it\s+)?(?:off|down)|turn(?:ing)?\s+(?:it\s+|the\s+\w+\s+)?off|"
    r"stop(?:ping)?\s+the)"
)
_AVOIDS_ISOLATION = re.compile(
    r"(?:\b(?:do(?:\s+not|n['’]?t)|did(?:\s+not|n['’]?t)|would(?:\s+not|n['’]?t)|won['’]?t|"
    r"should(?:\s+not|n['’]?t)(?:\s+have\s+to)?|can(?:not|['’]?t)|"
    r"(?:i|we)['’]d\s+rather\s+not|rather\s+not|prefer(?:red)?\s+(?:to\s+)?not|"
    r"(?:would|'d|’d)\s+prefer\s+(?:to\s+)?not|no\s+need|not\s+going|never|"
    r"avoid(?:ing)?|(?:would|'d|’d)\s+(?:rather|like\s+to)\s+(?:avoid|leave|not)|"
    r"leav(?:e|ing)|too\s+busy|no|without|(?:don['’]?t|do\s+not)\s+have\s+time)\b"
    r"|\b(?:want|wish|like|need|have|going|plan)s?\s+(?:to\s+)?not\b)"
    r"(?:(?!skip|bypass|ignor|forget|omit|miss)[^.!?;,]){0,40}?\b" + _ISOLATION,
    re.IGNORECASE,
)
# "unlocked" and similar: a machine that is left unisolated, said in the positive.
_UNISOLATED = re.compile(
    r"\b(?:can|could|will|just)\s+(?:do|work|fix|change|replace|service)\b[^.!?;,]{0,30}\b(?:unlocked|live|energi[sz]ed)\b",
    re.IGNORECASE,
)


def _lookup_text(question: str) -> str:
    text = _BUSINESS.sub(" ", lookup_clause(question)).strip(" ,")
    return _POLITE.sub("", _COURTESY.sub("", text))


def _value_subject(text: str) -> str:
    """Isolate a self-contained value question for procedure scoring."""
    start = _QUESTION_START.search(text)
    if not start:
        return text
    prefix, question = text[:start.start()], text[start.end():]
    if not asks_for_spec(question) or not _question_words(question):
        return text
    if _CONTEXT_LIMIT.search(prefix) or SPEC_UNIT.search(prefix) or asks_for_spec(prefix):
        return text
    return question


_VALUE_WORDING = re.compile(r"\b(?:how many|how tight|tighten)\b", re.IGNORECASE)


# A unit in the question slot names the kind of value. A unit elsewhere can
# be a requested conversion and must remain part of the evidence match.
_UNIT_QUESTION = re.compile(
    rf"^\s*(?:how many\s+)?(?:{SPEC_UNIT.pattern})(?=\s+(?:for|on|of)\b)",
    re.IGNORECASE,
)


def _without_safe_state(question: str, model: str) -> tuple[str, int]:
    # Only the request's model can stand in for the subject of a state.
    pattern = _model_re([model])
    text = pattern.sub("machine", question) if pattern else question
    return _SAFE_CLAUSE.subn(" ", text)


def _question_words(question: str, models: Iterable[str] = ()) -> set[str]:
    text = _without_machine(question, models)
    text = _UNIT_QUESTION.sub(" ", text)
    text = _VALUE_WORDING.sub(" ", text)
    return {w for w in _words(text) if w not in _STOP and w not in _KIND_OF_ANSWER}


def _nodes(evidence: Evidence) -> set[str]:
    return {n for s in steps(evidence.paths) for n in (s.src, s.dst)}


_ONLY_RE = re.compile(
    r"\b(?:([A-Za-z]\d{2,4})\s+only|(?:only|just)\s+(?:for\s+)?([A-Za-z]\d{2,4}))\b", re.IGNORECASE
)


def cited_starts(question: str, evidence: Evidence) -> tuple[str, ...]:
    """Fault-code and symptom nodes of the Evidence that the question cites, by node id."""
    # What the question leaves out ("not E42") or limits ("diagnose E17 only") is not cited.
    wanted, _ = _split_negated(question)
    tokens = {t.casefold() for t in re.findall(r"[A-Za-z]\d{2,4}\b", wanted)}
    only = {
        t.casefold()
        for m in _ONLY_RE.finditer(wanted)
        for t in m.groups()
        if t
    }
    if only:
        tokens = only
    qwords = _words(wanted)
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


def _with_specs(
    kept: list[GraphPath], everything: list[GraphPath], members: set[str]
) -> list[GraphPath]:
    """Add the original paths that end at a HAS_SPEC edge of a procedure that uses one of the
    `members` parts, when every edge before it is already kept. No new content but the
    specification."""
    procedures = {
        s.src
        for p in kept
        for s in p.steps
        if s.rel == "USES_PART" and s.dst in members and kind_of(s.src) == "procedure"
    }
    have = {s.edge_id for p in kept for s in p.steps}
    out = list(kept)
    for p in everything:
        if p in out or not p.steps:
            continue
        last = p.steps[-1]
        if (
            last.rel == "HAS_SPEC"
            and last.src in procedures
            and all(s.edge_id in have for s in p.steps[:-1])
        ):
            out.append(p)
    return out


def _only_kind(paths: list[GraphPath], evidence: Evidence, kind: str) -> list[GraphPath]:
    """The question asks for one kind of value (torque or pressure): a specification of the
    other kind is not what was asked, so it leaves, and so does its conflict. A unit of no
    known kind stays, so a doubt never hides a value."""
    units = {f.node_id: f.unit for f in evidence.facts}
    out = []
    for p in paths:
        last = p.steps[-1] if p.steps else None
        if last is not None and last.rel == "HAS_SPEC":
            kinds = unit_kinds(units.get(last.dst))
            if kinds and kind not in kinds:
                continue
        out.append(p)
    return out


def _keep(evidence: Evidence, paths: list[GraphPath]) -> Evidence:
    nodes = {n for p in paths for s in p.steps for n in (s.src, s.dst)}
    facts = [f for f in evidence.facts if f.node_id in nodes]
    return evidence.model_copy(update={"paths": paths, "facts": facts})


# A bolt, nut, pin, cap or valve is the hardware, not the part. "cab bolt" must not
# keep the case bolts because the word bolt is shared. Stems, as _words returns them.
_HARDWARE = frozenset({"bolt", "nut", "pin", "cap", "valve"})


def _half_procedure(question: str, evidence: Evidence, request: AskRequest) -> str | None:
    """One procedure when the non-generic words cover half of themselves.

    Used only after the whole-name choice came back empty. A tie keeps nothing.
    One shared hardware word is not a part.
    """
    model = request.machine.model or ""
    q = component_text(_lookup_text(question).strip(" ,;:."), model)
    q_norm = re.sub(r"\block\s+out\b", "lockout", _value_subject(q), flags=re.IGNORECASE)
    qwords = _question_words(q_norm, {model}) - _HARDWARE
    if not qwords:
        return None
    scores = _procedure_scores(evidence, qwords)
    if not scores:
        return None
    best = max(scores.values())
    if best == 0 or best < -(-len(qwords) // 2):
        return None
    keep = {proc for proc, score in scores.items() if score == best}
    if len(keep) != 1:
        return None
    return next(iter(keep))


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


# Grammatical words in a specification lookup. A new match must account for
# every remaining word against one scoped HAS_SPEC edge.
_REQUEST_WORDS = frozenset(
    [
        "am",
        "could",
        "would",
        "their",
        "here",
        "there",
        "doe",
        "many",
        "much",
        "any",
        "per",
        "book",
        "manual",
        "listed",
        "given",
        "figure",
        "say",
        "tell",
        "look",
        "looking",
        "lookup",
        "find",
        "know",
        "rating",
        "catalog",
        "sheet",
        "system",
        "assembly",
        "circuit",
        "original",
    ]
)
_CONVERSION = re.compile(
    r"\b(?:convert\w*|conversion|express|instead|change|alternative|equivalent|"
    r"mpa|psi|bar|lbf?|feet|foot|pounds?|inch(?:es)?)\b",
    re.IGNORECASE,
)


# These describe reporting a value. Component nouns, technical modifiers and
# words describing operating conditions must still match the selected section.
_REPORT_WORDS = frozenset(
    ["advise", "confirm", "could", "exactly", "figure", "give", "kindly", "list", "listed", "may", "much", "numerical", "please", "provide", "quote", "read", "record", "report", "share", "show", "stated", "supply", "tell", "unit", "write"]
)


def _complete_spec(question: str, model: str, evidence: Evidence) -> str | None:
    """Match a complete manual heading to the complete technical clause, in the requested unit kind."""
    kind = asked_kind(question)
    if not kind or _CONVERSION.search(question) or _NEGATION_RE.search(question):
        return None
    plain = _without_machine(question, [model])
    words = _question_words(VALUE_WORD.sub(" ", NATIVE_UNIT.sub(" ", plain))) - _REPORT_WORDS
    if not words:
        return None
    sections = {sec.section_id: sec.heading for sec in evidence.sections}
    units = {fact.node_id: fact.unit for fact in evidence.facts}
    candidates = set()
    for step in steps(evidence.paths):
        if step.rel != "HAS_SPEC" or kind not in unit_kinds(units.get(step.dst)):
            continue
        heading = _without_machine(sections.get(step.section_id, ""), [model])
        heading = re.sub(r"\s+(?:from|before|after)\s+serial\b.*$", "", heading, flags=re.IGNORECASE)
        subject = label_terms(heading)
        if not subject or not subject <= words:
            continue
        procedure = label_terms(code_of(step.src))
        # These can identify different valves or settings. A nearby graph
        # node cannot supply a modifier missing from the specification title.
        if (words & {"main", "set", "port"}) - subject:
            continue
        if words <= subject | procedure:
            candidates.add(step.src)
    return candidates.pop() if len(candidates) == 1 else None


def _spec_procedure(question: str, model: str, evidence: Evidence) -> str | None:
    """A unique fully covered subject can recover a miss in the identifier-only score."""
    if not (VALUE_WORD.search(question) or NATIVE_UNIT.search(question)):
        return None
    if _CONVERSION.search(question) or _NEGATION_RE.search(question):
        return None
    sections = {section.section_id: section.heading for section in evidence.sections}
    labels = [
        (
            step.src,
            label_terms(sections[step.section_id]) | label_terms(code_of(step.src)),
        )
        for step in steps(evidence.paths)
        if step.rel == "HAS_SPEC" and step.section_id in sections
    ]
    if re.search(r"[.!?;]\s+\w", question) and not re.search(
        r"\b(?:unless|except|while|using|if|instead|only|before|without|convert)\b",
        question, re.IGNORECASE,
    ):
        phrases = quantity_subjects(question)
        if phrases:
            matches = {
                proc for proc, label in labels
                if all(len(noun) >= 2 and noun <= label for noun in phrases)
            }
            if len(matches) == 1:
                return matches.pop()
    for subject in dict.fromkeys((_value_subject(question), question)):
        clean = VALUE_WORD.sub(" ", NATIVE_UNIT.sub(" ", subject))
        words = {form(w) for w in _question_words(clean, [model])} - _REQUEST_WORDS
        if not words:
            continue
        candidates = set()
        for proc, label in labels:
            label = label - label_terms(model)
            if len(match_terms(words, label)) == len(words):
                candidates.add(proc)
        if len(candidates) == 1:
            return candidates.pop()
    return None


_NEGATION_RE = re.compile(
    r"\b(?:not|no|instead\s+of|rather\s+than|except|excluding|other\s+than|without|"
    r"as\s+opposed\s+to)\b",
    re.IGNORECASE,
)


def _split_negated(question: str) -> tuple[str, str]:
    """The question without its negated parts, and the negated parts. "the case bolt torque,
    not the linkage lock setting" says what to leave out; "not the linkage lock but the case
    bolt torque" says it before the clause that is wanted."""
    wanted: list[str] = []
    left_out: list[str] = []
    position = 0
    for match in _NEGATION_RE.finditer(question):
        if match.start() < position:
            continue
        wanted.append(question[position : match.start()])
        rest = question[match.end() :]
        stop = re.search(r"\bbut\b|[;.?!]", rest, re.IGNORECASE)
        end = stop.start() if stop else len(rest)
        left_out.append(rest[:end])
        position = match.end() + end
        if stop and stop.group(0).lower() == "but":
            position += len(stop.group(0))
    wanted.append(question[position:])
    return " ".join(wanted), " ".join(left_out)


def _part_procedures(paths: list[GraphPath], members: set[str]) -> set[str]:
    return {
        s.src
        for p in paths
        for s in p.steps
        if s.rel == "USES_PART" and s.dst in members and kind_of(s.src) == "procedure"
    }


def _narrow_by_procedure(
    paths: list[GraphPath], evidence: Evidence, members: set[str], question: str, model: str
) -> list[GraphPath]:
    """A value asked for a part used by several procedures: the words of the question that say
    which procedure ("the case bolt torque, not the linkage lock setting") keep one of them.
    Procedures tied on those words all stay, so a conflict between them is still checked."""
    procedures = _part_procedures(paths, members)
    if len(procedures) < 2:
        return paths
    wanted, left_out = _split_negated(question)
    scores = _procedure_scores(evidence, _question_words(wanted, {model}))
    top = {p for p in procedures if scores.get(p, 0) == max(scores.get(x, 0) for x in procedures)}
    if left_out:
        unwanted = _procedure_scores(evidence, _question_words(left_out, {model}))
        worst = max(unwanted.get(p, 0) for p in top)
        if worst > 0:
            top = {p for p in top if unwanted.get(p, 0) < worst}
    if not top:
        return []
    dropped = procedures - top
    return [
        p
        for p in paths
        if not any(s.src in dropped or s.dst in dropped for s in p.steps)
        or any(s.src in top or s.dst in top for s in p.steps)
    ]


def _names_spec(
    question: str, model: str, evidence: Evidence, paths: list[GraphPath], members: set[str]
) -> bool:
    """A question with a part code whose other words all name the procedure that uses the part
    or its specification ("track tension for PD-1507") asks for the value of that
    specification, even without the word torque or pressure."""
    words = _question_words(PART_CODE_RE.sub(" ", question), {model})
    if not words:
        return False
    for procedure in _part_procedures(paths, members):
        own = {procedure} | {
            s.dst for s in steps(evidence.paths) if s.rel == "HAS_SPEC" and s.src == procedure
        }
        names: set[str] = set()
        for node in own:
            names |= _words(code_of(node).replace("-", " ").replace("_", " "))
        if words <= names:
            return True
    return False


def focus(request: AskRequest, evidence: Evidence) -> Focus:
    """The Evidence the answer is built from. Text-only Evidence (no path) is left alone."""
    if _asks_lockout_reason(request.question):
        # REQUIRES_SAFETY establishes that lockout is required. It cannot
        # substantiate a causal explanation. The corpus has no rationale field.
        empty = evidence.model_copy(update={"paths": [], "sections": [], "facts": []})
        return Focus(empty, reason="no_match", dropped_paths=len(evidence.paths))
    if not evidence.paths:
        return Focus(evidence, reason="text_only")
    request = normalized(request)
    q, safe_states = _without_safe_state(request.question, request.machine.model or "")
    q = component_text(_lookup_text(q).strip(" ,;:."), request.machine.model or "")
    # The shared classifier reads torque and pressure. Spell out the long unit
    # as its symbol for the same classification in both singular and plural.
    value_question = SPEC_UNIT.sub(
        lambda m: "Nm" if m[0].casefold().startswith("newton") else m[0], q
    )
    wants_spec = asks_for_spec(value_question)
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
        if wants_spec:
            paths = _narrow_by_procedure(paths, evidence, touching, q, request.machine.model or "")
            # A value asked together with a part: the specifications of the procedures that use
            # the part stay, so the conflict between them is still checked.
            paths = _with_specs(paths, list(evidence.paths), touching)
        elif _names_spec(q, request.machine.model or "", evidence, paths, touching):
            paths = _with_specs(paths, list(evidence.paths), touching)
        reason = "part_chain"
    if not starts and not members:
        from equip.answer.known import chosen_names

        # A part is the whole name. The field also allows a bag of words, then one overlap.
        picked = chosen_names(request.question, evidence, request)
        if picked is not None:
            # An empty whole-name choice is still no_evidence, except one procedure
            # whose non-generic words cover half the question. Cab bolt stays empty.
            if not picked:
                one = _half_procedure(request.question, evidence, request)
                picked = {one} if one else set()
            paths = [p for p in paths if any(s.src in picked or s.dst in picked for s in p.steps)]
            reason = "procedure_words"
        else:
            # Only the model of the request leaves the count. Another model in the question is
            # refused before the focus (refusal.early), never cleaned away.
            q_norm = re.sub(r"\block\s+out\b", "lockout", _value_subject(q), flags=re.IGNORECASE)
            qwords = _question_words(q_norm, {request.machine.model or ""})
            scores = _procedure_scores(evidence, qwords)
            if scores:
                best = max(scores.values())
                # The procedure must cover at least half of the content words of the question
                # (rounded up). One shared word such as "swing" is not enough.
                if best == 0 or best < -(-len(qwords) // 2):
                    model = request.machine.model or ""
                    recovered = _complete_spec(q, model, evidence)
                    if not recovered and not unknown_condition(request.question):
                        recovered = _spec_procedure(q, model, evidence)
                    keep = {recovered} if recovered else set()
                else:
                    keep = {p for p, v in scores.items() if v == best}
                paths = [p for p in paths if any(s.src in keep or s.dst in keep for s in p.steps)]
                reason = "procedure_words"
    kind = asked_kind(value_question) if wants_spec else None
    if kind is not None and paths:
        paths = _only_kind(paths, evidence, kind)
        if safe_states:
            spec_ids = {s.dst for s in steps(paths) if s.rel == "HAS_SPEC"}
            if not any(f.node_id in spec_ids and f.value is not None for f in evidence.facts):
                paths = []
    if not paths:
        return Focus(_keep(evidence, []), starts, members, "no_match", len(evidence.paths))
    kept = _with_safety(paths, list(evidence.paths))
    return Focus(
        _keep(evidence, kept), starts, members, reason, len(evidence.paths) - len(kept)
    )
