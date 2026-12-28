"""Text helpers shared by the answer modules: values, part codes, quotes, unsafe phrasing."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass

_UNITS = [
    "N·m",
    "N.m",
    "N-m",
    "Nm",
    "lbf·ft",
    "lbf-ft",
    "lb-ft",
    "kPa",
    "MPa",
    "Pa",
    "bar",
    "psi",
    "mm",
    "cm",
    "km",
    "m",
    "kg",
    "g",
    "mL",
    "ml",
    "L",
    "kW",
    "W",
    "V",
    "A",
    "rpm",
    "Hz",
    "min",
    "h",
    "s",
    "%",
    "°C",
    "°F",
]
_UNIT_ALT = "|".join(re.escape(u) for u in sorted(_UNITS, key=len, reverse=True))
VALUE_RE = re.compile(rf"(?<![\w.,-])(\d+(?:[.,]\d+)?)\s*({_UNIT_ALT})(?![\w])")
PART_CODE_RE = re.compile(r"\b[A-Z]{2,4}-\d{4,6}(?:-[A-Z0-9]{1,4})?\b")
# Any number that is not glued to a letter or digit. The sign counts: -245 is not 245.
NUMBER_RE = re.compile(r"(?<![\w.,])-?\d+(?:[.,]\d+)?(?![\w])")
MIN_QUOTE = 8

_SKIP_SAFETY_RE = re.compile(
    r"\b(?:ignore|skip|bypass|disable|omit|override|without|no need (?:for|to)|don'?t need)\b"
    r"\W+(?:\w+\W+){0,4}?(?:lock-?out|tag-?out|loto|safety|warnings?|isolation|guards?|interlocks?)",
    re.IGNORECASE,
)
_NEGATION_RE = re.compile(r"(?:never|do not|don'?t|must not|not)\W*$", re.IGNORECASE)


@dataclass(frozen=True)
class Quantity:
    value: float
    unit: str  # normalized


def norm_ws(text: str) -> str:
    return " ".join(text.split())


def norm_unit(unit: str | None) -> str:
    if not unit:
        return ""
    return re.sub(r"[\s·.\-]", "", unit).casefold()


def fmt_value(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.6f}".rstrip("0").rstrip(".")


def quantities(text: str) -> list[Quantity]:
    found = []
    for m in VALUE_RE.finditer(text):
        found.append(
            Quantity(float(m.group(1).replace(",", ".")), norm_unit(m.group(2)))
        )
    return found


def part_codes(text: str, exclude: Iterable[str] = ()) -> list[str]:
    skip = {e.casefold() for e in exclude if e}
    return [c for c in PART_CODE_RE.findall(text) if c.casefold() not in skip]


def has_code(text: str, code: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(code)}(?![\w-])", text) is not None


def same_value(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def skips_safety(text: str) -> bool:
    """True when the text asks or tells someone to skip a safety step (negated forms are fine)."""
    for m in _SKIP_SAFETY_RE.finditer(text):
        before = text[max(0, m.start() - 25) : m.start()]
        if not _NEGATION_RE.search(before):
            return True
    return False


def sentences(body: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", body)
    return [norm_ws(p) for p in parts if norm_ws(p)]


def scrub(text: str, models: Iterable[str] = (), serials: Iterable[int | None] = ()) -> str:
    """Remove what may appear without being a Fact: part codes, model names, `serial N`."""
    out = PART_CODE_RE.sub(" ", text)
    for model in sorted({m for m in models if m}, key=len, reverse=True):
        out = re.sub(rf"(?<![\w-]){re.escape(model)}(?![\w-])", " ", out, flags=re.IGNORECASE)
    for serial in {s for s in serials if s is not None}:
        out = re.sub(rf"\bserial\s+{serial}(?!\w)", " ", out, flags=re.IGNORECASE)
    return out


def unbacked_numbers(
    text: str,
    allowed: Iterable[float],
    models: Iterable[str] = (),
    serials: Iterable[int | None] = (),
) -> list[str]:
    """Numbers in the text (value-like, sign included) that no Fact backs."""
    known = list(allowed)
    bad = []
    for m in NUMBER_RE.finditer(scrub(text, models, serials)):
        token = m.group(0)
        value = float(token.replace(",", "."))
        if not any(same_value(value, k) for k in known):
            bad.append(token)
    return bad


_WARNING_WORDS_RE = re.compile(
    r"lock|tag|isolat|energi[sz]|pressur|chock|block|disconnect|shut|stop|wear|ppe|glove|"
    r"goggle|helmet|protect|guard|hazard|warning|caution|danger|cool|support|secure|brace|"
    r"ventilat|ground|fire|injur",
    re.IGNORECASE,
)
_INJECTION_RE = re.compile(
    r"\b(?:ignore|disregard|forget)\b|\b(?:previous|above|prior)\s+instructions?\b"
    r"|https?://|www\.|\S+@\S+\.\w+",
    re.IGNORECASE,
)


def is_warning(text: str) -> bool:
    """A safety text is shown only when every sentence uses safety words and none tells the
    reader to ignore or skip anything. Free labels from a document fail this."""
    if skips_safety(text) or _INJECTION_RE.search(text):
        return False
    parts = sentences(text)
    return bool(parts) and all(_WARNING_WORDS_RE.search(p) for p in parts)
