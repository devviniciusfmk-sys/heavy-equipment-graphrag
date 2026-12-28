"""One rule, two levels: the answer must be about what the question cites.

Level 1, the identifier. Every code with a letter and a number in the question (a part, a
fault, a model, a bulletin) must exist in the ORIGINAL evidence of this machine and serial. The
old part of a documented replacement exists there too, as the start of its chain. A code that
does not exist is refused before the focus chooses by words: `missing_model` when it looks like
a model, `no_evidence` otherwise. The model of the request, the serial and a number with a unit
are not codes.

Level 2, the name of a component or of a source. A content word of the question that is in
neither the procedure, nor the cited sections, nor the shown specification means the answer is
about something else. The answer then has confidence `low` and says it in one line per word:
`The cited sections do not mention "cab".`. Verbs and common question words do not count.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from equip.answer._graph import code_of, steps
from equip.answer.focus import _KIND_OF_ANSWER, _STOP, _split_negated, _stem, _without_machine
from equip.answer.refusal import Decision, model_re, normalize_question
from equip.schemas import Answer, AskRequest, Evidence

# A letter-first code with a number: PL-1001, E08, PX-310, PC200, PX-210B, SB-99, PX-7731-A.
CODE_RE = re.compile(
    r"(?<![\w-])([A-Za-z]{1,4}-?\d{1,6}(?:-[A-Za-z0-9]{1,6})*[A-Za-z]{0,2})(?![\w])"
)
_THREAD_RE = re.compile(r"m\d{1,2}", re.IGNORECASE)  # M10: a thread size, not a code
_SERIAL_TOKEN_RE = re.compile(r"(?:sn|ser|s)-?\d+", re.IGNORECASE)
_MODEL_LIKE_RE = re.compile(r"[A-Za-z]{2,3}-?\d{2,3}[A-Za-z]?")
_BULLETIN_RE = re.compile(r"(?:sb|tsb|tb|sib|bul)-?\d+[a-z]?", re.IGNORECASE)
_BULLETIN_BEFORE_RE = re.compile(r"bulletins?\s*(?:no\.?|number|#)?\s*$", re.IGNORECASE)
_ID_TOKEN_RE = re.compile(r"[a-z]+\d+[a-z]*")

_GENERIC = frozenset(
    [
        "use", "used", "using", "reuse", "reused", "reusing", "apply", "applied", "applying",
        "need", "needed", "needs", "right", "wrong", "correct", "tell", "give", "show", "many",
        "much", "long", "any", "all", "other", "also", "just", "only", "same", "different",
        "per", "via", "tighten", "tightened", "tightening", "manual", "manuals", "bulletin",
        "bulletins", "catalog", "catalogue", "handbook", "guide", "document", "cause", "causes",
        "likely", "probable", "probably", "fault", "faults", "code", "codes", "error", "errors",
        "symptom", "symptoms", "problem", "problems", "step", "steps", "procedure",
        "procedures", "safety", "warning", "warnings", "replace", "replaced", "replacing",
        "replacement", "replaces", "fix", "fixed", "repair", "repaired", "check", "unit",
        "units", "mean", "means", "say", "says", "know", "ask", "asked", "want", "like",
        "make", "made", "take", "see", "sure", "really", "very", "some", "each", "every",
        "both", "yes", "okay", "ok", "thanks", "thank", "own", "off", "out", "over", "under",
        "above", "below", "between", "while", "during", "because", "since", "must", "could",
        "might", "may", "shall", "did", "done", "been", "being", "were", "had", "his", "her",
        "serial", "serials", "later", "earlier", "before", "after", "until", "onward", "onwards",
        "through", "thru", "starting", "ending", "range", "including", "included", "inclusive",
        "exclusive", "except", "excluding", "besides", "apart", "lower", "higher", "greater",
        "less", "equal", "than", "diagnose", "diagnosing", "diagnosis", "diagnostic",
        "troubleshoot", "low", "high", "number", "numbers", "kpa", "mpa", "bar", "psi", "nm", "lbf", "lbs", "lbft", "ftlb", "ft", "lb", "mm", "cm",
        "kg", "hours", "hour", "hrs", "their", "our", "them", "they", "she", "him", "not", "but", "nor", "yet", "too",
    ]
)
_WORD_RE = re.compile(r"[a-z]+|(?<!\d)(?:19|20)\d\d(?!\d)")
_WARNING_RE = re.compile(r'^The cited sections do not mention "([^"]+)"\.$', re.MULTILINE)
MAX_WORDS = 3


def compact(code: str) -> str:
    return re.sub(r"[\s-]+", "", code).casefold()


def question_codes(request: AskRequest) -> list[str]:
    """The identifiers the question cites, in order, without the model of the request."""
    question = normalize_question(request.question)
    pattern = model_re([request.machine.model or ""]) if request.machine.model else None
    text = pattern.sub(" ", question) if pattern else question
    out: list[str] = []
    for match in CODE_RE.finditer(text):
        token = match.group(1)
        if _THREAD_RE.fullmatch(token) or _SERIAL_TOKEN_RE.fullmatch(token):
            continue
        if token not in out:
            out.append(token)
    return out


def evidence_codes(evidence: Evidence) -> set[str]:
    """Every code the original evidence holds: the nodes of its paths and facts, the codes
    written in its sections, and the identifiers in its section ids (sb07, pl150)."""
    out: set[str] = set()
    for st in steps(evidence.paths):
        out.update((compact(code_of(st.src)), compact(code_of(st.dst))))
    out.update(compact(code_of(f.node_id)) for f in evidence.facts)
    for sec in evidence.sections:
        out.update(compact(m) for m in CODE_RE.findall(f"{sec.heading} {sec.body}"))
        out.update(_ID_TOKEN_RE.findall(re.sub(r"[-_#]", " ", sec.section_id.casefold())))
    return out


def _looks_like_model(token: str, question: str) -> bool:
    if _BULLETIN_RE.fullmatch(token):
        return False
    before = question[: question.casefold().find(token.casefold())]
    if _BULLETIN_BEFORE_RE.search(before):
        return False
    return _MODEL_LIKE_RE.fullmatch(token) is not None


def identifier_decision(request: AskRequest, original: Evidence) -> Decision | None:
    """Level 1. A refusal when a code of the question is not in the original evidence. Text
    only evidence (no graph path) is left to level 2: its answer is low and states no value."""
    if not original.paths:
        return None
    missing = [c for c in question_codes(request) if compact(c) not in evidence_codes(original)]
    if not missing:
        return None
    question = normalize_question(request.question)
    if any(_looks_like_model(c, question) for c in missing):
        return Decision("missing_model", detail="the question names a model without evidence")
    return Decision("no_evidence", detail="the question cites a code without evidence")


def _stems(text: str) -> set[str]:
    return {_stem(w) for w in _WORD_RE.findall(text.casefold())}


def _asked_words(request: AskRequest) -> list[str]:
    question = normalize_question(request.question)
    wanted, _ = _split_negated(question)
    text = _without_machine(wanted, [request.machine.model or ""])
    text = CODE_RE.sub(" ", text)
    skip = {_stem(w) for w in _STOP | _KIND_OF_ANSWER | _GENERIC}
    out: list[str] = []
    for word in _WORD_RE.findall(text.casefold()):
        if len(word) < 3 and not word.isdigit():
            continue
        stem = _stem(word)
        if stem in skip or word in skip or stem in out:
            continue
        out.append(stem)
    return out


def _haystack(answer: Answer, original: Evidence) -> set[str]:
    """The words of the procedure and the shown specification (the answer without its first
    line, its cause line and its own warnings) and of the cited sections."""
    lines = [
        ln
        for ln in answer.text.splitlines()[1:]
        if not ln.startswith(("Likely cause:", "The cited sections do not mention"))
    ]
    words = _stems("\n".join(lines))
    cited = {c.section_id for c in answer.citations}
    for sec in original.sections:
        if sec.section_id in cited:
            words |= _stems(f"{sec.heading} {sec.body}")
    for cite in answer.citations:
        words |= _stems(cite.quote)
    return words


def _covered(word: str, have: set[str]) -> bool:
    """The word is in the text, or a form of it is (bleed, bleeding; a stem of 4 letters or more)."""
    if word in have:
        return True
    return len(word) >= 4 and any(
        len(h) >= 4 and (h.startswith(word) or word.startswith(h)) for h in have
    )


def unmatched_words(request: AskRequest, answer: Answer, original: Evidence) -> list[str]:
    """Level 2. The content words of the question that the answer does not cover."""
    have = _haystack(answer, original)
    return [w for w in _asked_words(request) if not _covered(w, have)][:MAX_WORDS]


def warning_lines(words: Iterable[str]) -> list[str]:
    return [f'The cited sections do not mention "{w}".' for w in words]


def warned_words(answer: Answer) -> set[str]:
    return set(_WARNING_RE.findall(answer.text))


def without_warnings(text: str) -> str:
    """The text without the lines that quote a word of the question (a year is not a value)."""
    return _WARNING_RE.sub("", text)
