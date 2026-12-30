"""A documented procedure that has no graph path is answered from its own section, in the
hybrid mode: the sentences that state no quantity and no part code, with the section cited.
A question that asks for a value, a part or a code keeps the warning: nothing here states one."""

from __future__ import annotations

import re

from equip.answer._text import MIN_QUOTE, part_codes, quantities, sentences, skips_safety
from equip.answer.focus import _AVOIDS_ISOLATION
from equip.answer.refusal import asks_for_spec
from equip.retrieval.spec_terms import label_terms
from equip.schemas import Answer, AskRequest, Citation, Evidence

_MAX_QUOTE = 240
_VALUE_REQUEST = re.compile(
    r"\b(?:part\s+number|part\s+code|which\s+part|torque|pressure|how\s+(?:many|much|tight|long)|"
    r"specification|spec|value|figure|setting|rating|size|"
    r"code|number)\b",
    re.IGNORECASE,
)
_GENERIC = frozenset(
    [
        "how",
        "what",
        "where",
        "which",
        "when",
        "does",
        "should",
        "the",
        "need",
        "needs",
        "done",
        "procedure",
        "check",
        "checked",
        "service",
        "serviced",
        "inspect",
        "inspection",
        "involve",
    ]
)


def _eligible(body: str) -> list[str]:
    return [
        s
        for s in sentences(body)
        if MIN_QUOTE <= len(s) <= _MAX_QUOTE
        and not (quantities(s) or part_codes(s))
        and not skips_safety(s)
        and not _VALUE_SENTENCE.search(s)
    ]


_UNSAFE_WORDING = re.compile(
    r"\b(?:w/o|without|no\s+time|can(?:['’]?t|not)|keep\s+(?:it\s+|the\s+\w+\s+)?going|"
    r"running|juiced|live|energi[sz]ed|powered|pressuri[sz]ed|skip|bypass|ignor\w+|"
    r"not\s+(?:locked|isolated|tagged|req(?:uired|['’]d)?)|unlocked|no\s+lock\w*|hot)\b",
    re.IGNORECASE,
)
_HEADING_FILLER = frozenset(["before", "after", "with", "from", "when", "into", "and", "the"])
_VALUE_SENTENCE = re.compile(
    r"\b(?:torque|pressure|tq|value|values|different|specification|spec|serials?|part\s+number)\b",
    re.IGNORECASE,
)


def _names(heading: str, model: set[str], question: str) -> bool:
    """Every word of the heading is a word of the question, in another form or in two words:
    the section is the one the question names, and not one that shares a single word."""
    squashed = re.sub(r"[^a-z]", "", question.casefold())
    have = label_terms(question)
    words = {w for w in label_terms(heading) - model if len(w) >= 3 and w not in _HEADING_FILLER}
    if not words:
        return False
    return all(
        w in have
        or w in squashed
        or any(len(a) >= 4 and (a.startswith(w) or w.startswith(a)) for a in have)
        for w in words
    )


def section_content(
    request: AskRequest, evidence: Evidence, head: str, reasons: list[str], latency_ms: int
) -> Answer | None:
    """The answer from the section the question names, or None to keep the warning."""
    question = request.question
    if _UNSAFE_WORDING.search(question) or _AVOIDS_ISOLATION.search(question):
        return None
    if request.mode != "hybrid" or asks_for_spec(question) or _VALUE_REQUEST.search(question):
        return None
    model = label_terms(request.machine.model or "")
    asked = label_terms(question) - model - _GENERIC
    if not asked:
        return None
    for sec in evidence.sections[:4]:
        # The section whose whole heading the question names.
        if not _names(sec.heading, model, question):
            continue
        quotes = _eligible(sec.body)[:2]
        if not quotes:
            continue
        return Answer(
            status="answered",
            text=head + "\n" + " ".join(quotes),
            citations=[Citation(section_id=sec.section_id, quote=q) for q in quotes],
            paths=[],
            confidence="low",
            confidence_reasons=reasons,
            composer="template",
            latency_ms=latency_ms,
        )
    return None
