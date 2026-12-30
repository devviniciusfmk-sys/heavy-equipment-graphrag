"""Third barrier: a valued answer needs a condition on the safe list.

Known words (model, series, code, part, value type, question, greeting and a
permitted safe state) are removed. A condition that still says something else
is unknown. The check does not decide the reply; verify.enforce does.
"""

from __future__ import annotations

import re

_SERIAL = re.compile(
    r"\b(?:not\s+)?(?:before|after|below|under|above|over|from)\s+serials?\s+\d+\b"
    r"|\bfor\s+serials?\s+(?:below|under|above|over|before|after)\s+\d+\b"
    r"|\bserials?(?:\s+(?:numbers?|no\.?|#))?\s*[:.]?\s*\d[\d.]*(?:\s*(?:to|and|-|–)\s*\d[\d.]*)?"
    r"|\bs\s*/\s*n\b\.?\s*:?\s*\d[\d.]*"
    r"|\bs\s*\.\s*n\b\.?\s*:?\s*\d[\d.]*"
    r"|\bsn\b\.?\s*:?\s*\d[\d.]*"
    r"|\bonly\s+and\s+no\s+others\b",
    re.IGNORECASE,
)
_CODE = re.compile(
    r"\b[a-z]{1,5}\s*[-–]?\s*\d{2,7}(?:\s*[-–]\s*[a-z0-9]+)?\b",
    re.IGNORECASE,
)
_NEGATED_SAFE = re.compile(
    r"\b(?:without\b(?:\s+\w+){0,6}?\s*(?:lock\w*|shut\w*|engine\s+off)"
    r"|before\s+it\s+is\s+locked"
    r"|never\s+shut"
    r"|not\s+locked\s+out"
    r"|(?:have\s+)?not\s+locked\s+out"
    r"|cannot\s+be\s+shut"
    r"|if\s+it\s+cannot\s+be\s+shut)\b",
    re.IGNORECASE,
)
_LEAD = r"(?:with|while|when|once|after|before|if)\s+"
_SUBJECT = (
    r"(?:the\s+|my\s+|our\s+)?"
    r"(?:engine|machine|motor|ignition|power|pump|key|it|accumulator)"
)
_AUX = r"(?:(?:is|was|has\s+been)\s+)?(?:going\s+to\s+be\s+)?"
_SAFE_WORD = (
    r"off|not\s+running(?:\s+now)?|shut\s*down|stopped|"
    r"powered\s+(?:off|down)|discharged|bled|de-?energized"
)
_SAFE = re.compile(
    rf"(?:{_LEAD})?(?:"
    rf"{_SUBJECT}\s+{_AUX}(?:{_SAFE_WORD})"
    r"|locked\s+out"
    r"|shut\s*down"
    r"|after\s+(?:the\s+)?lock-?\s?out"
    r"|de-?energized"
    r"|not\s+running(?:\s+now)?"
    r"|powered\s+(?:off|down)"
    rf"|(?:the\s+)?(?:key|ignition)\s+{_AUX}off"
    rf"|(?:the\s+)?(?:engine|machine)\s+{_AUX}off"
    rf"|{_SUBJECT}\s+{_AUX}locked\s+out"
    rf"|{_SUBJECT}\s+{_AUX}(?:discharged|bled)"
    r")",
    re.IGNORECASE,
)
_MARKER = re.compile(
    r"\b(?:with|while|when|without|if|still|before|once|after)\b[^.,;!?]*",
    re.IGNORECASE,
)
_COPULA = re.compile(r"\b(?:is|are|was|were)\b[^.,;!?]*", re.IGNORECASE)
_QUESTION_COPULA = re.compile(
    r"\b(?:what|how|which|who|why|where)\s+$",
    re.IGNORECASE,
)
# A comma tail or a later sentence that only names the question, a contrast or a
# serial is not an operating condition. Markers inside the whole question still count.
_NOT_A_STATE = re.compile(
    r"^\s*(?:"
    r"what|how|which|who|why|where|give|can|could|should|do|does|"
    r"not|no|rather|instead|but|except|excluding|only|"
    r"serials?|s\s*/\s*n|s\s*\.\s*n|s\s*/|sn"
    r")\b",
    re.IGNORECASE,
)
_KNOWN = frozenset(
    {
        "a",
        "an",
        "the",
        "this",
        "that",
        "these",
        "those",
        "my",
        "our",
        "your",
        "i",
        "we",
        "you",
        "he",
        "she",
        "it",
        "they",
        "me",
        "us",
        "them",
        "its",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "am",
        "do",
        "does",
        "did",
        "can",
        "could",
        "should",
        "would",
        "may",
        "might",
        "will",
        "to",
        "of",
        "for",
        "in",
        "at",
        "by",
        "from",
        "and",
        "or",
        "but",
        "so",
        "what",
        "how",
        "which",
        "who",
        "why",
        "where",
        "please",
        "many",
        "much",
        "there",
        "here",
        "just",
        "also",
        "only",
        "into",
        "over",
        "under",
        "up",
        "with",
        "while",
        "when",
        "without",
        "if",
        "still",
        "before",
        "once",
        "after",
        "during",
        "hello",
        "hi",
        "hey",
        "morning",
        "greetings",
        "workshop",
        "customer",
        "waiting",
        "upstairs",
        "depot",
        "north",
        "site",
        "handover",
        "shift",
        "ended",
        "excavator",
        "loader",
        "tractor",
        "diesel",
        "hydraulics",
        "hydraulic",
        "engine",
        "machine",
        "motor",
        "pump",
        "key",
        "ignition",
        "accumulator",
        "line",
        "lines",
        "seal",
        "seals",
        "valve",
        "valves",
        "bearing",
        "hose",
        "hoses",
        "filter",
        "bolt",
        "bolts",
        "fitting",
        "fittings",
        "swing",
        "suction",
        "relief",
        "slew",
        "spool",
        "cylinder",
        "gland",
        "case",
        "drain",
        "return",
        "bucket",
        "track",
        "tracks",
        "tension",
        "pin",
        "roller",
        "idler",
        "sprocket",
        "cutting",
        "edge",
        "housing",
        "kit",
        "part",
        "parts",
        "torque",
        "tight",
        "tighten",
        "value",
        "values",
        "spec",
        "specs",
        "specification",
        "specified",
        "listed",
        "pressure",
        "kpa",
        "mpa",
        "psi",
        "bar",
        "nm",
        "ft",
        "lb",
        "bleed",
        "bleeding",
        "replace",
        "replacing",
        "replacement",
        "check",
        "checking",
        "shim",
        "shimming",
        "install",
        "remove",
        "removing",
        "fit",
        "change",
        "swap",
        "disconnect",
        "use",
        "applies",
        "apply",
        "repair",
        "associated",
        "goes",
        "lead",
        "tool",
        "tools",
        "diagnosed",
        "current",
        "oil",
        "slow",
        "leak",
        "leaks",
        "leaking",
        "noise",
        "worn",
        "cause",
        "mean",
        "means",
        "fault",
        "code",
        "indicate",
        "indicates",
        "lockout",
        "lock",
        "isolating",
        "isolate",
        "damaging",
        "damage",
        "optional",
        "required",
        "come",
        "comes",
        "number",
        "have",
        "has",
        "need",
        "want",
        "get",
        "give",
        "tell",
        "through",
        "about",
        "regarding",
        "using",
        "instead",
        "convert",
        "conversion",
        "express",
        "manual",
        "service",
        "bulletin",
        "documented",
        "now",
        "today",
        "new",
        "same",
        "hours",
        "hour",
        "hrs",
        "hr",
        "step",
        "steps",
        "extra",
        "right",
        "correct",
        "yes",
        "yeah",
        "ok",
        "okay",
        "exclusive",
        "endpoint",
        "endpoints",
        "later",
        "earlier",
        "higher",
        "lower",
        "least",
        "except",
        "excluding",
        "between",
        "than",
        "thread",
        "threads",
    }
)


def _normalize(question: str) -> str:
    text = question.replace("’", "'")
    text = re.sub(r"\b(she|he|it|engine|machine|pump|key)'s\b", r"\1 is", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _leftover(span: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", span.casefold())
    return [word for word in words if len(word) > 1 and word not in _KNOWN and not word.isdigit()]


def _spans(text: str) -> list[str]:
    found = [m.group(0) for m in _MARKER.finditer(text)]
    for match in _COPULA.finditer(text):
        if _QUESTION_COPULA.search(text[: match.start()]):
            continue
        found.append(match.group(0))
    pieces = [piece.strip() for piece in re.split(r"[,;]", text)]
    if len(pieces) > 1:
        found.extend(piece for piece in pieces[1:] if piece and not _NOT_A_STATE.match(piece))
    sentences = [sentence.strip() for sentence in re.split(r"[.!?]+", text)]
    if len(sentences) > 1:
        found.extend(
            sentence for sentence in sentences[1:] if sentence and not _NOT_A_STATE.match(sentence)
        )
    return found


def unknown_condition(question: str) -> bool:
    """True when a condition is left and it is not on the safe list."""
    text = _normalize(question)
    if not text:
        return False
    text = _SERIAL.sub(" ", text)
    text = _CODE.sub(" ", text)
    if _NEGATED_SAFE.search(text):
        return True
    text = _SAFE.sub(" ", text)
    return any(_leftover(span) for span in _spans(text))
