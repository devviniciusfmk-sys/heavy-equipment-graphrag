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
# Units of two letters or more are read in any case (400 PSI is 400 psi); one letter (m, g, A) is not.
_UNIT_ALT = "|".join(
    f"(?i:{u})" if len(u) > 1 and u.isalpha() else re.escape(u)
    for u in sorted(_UNITS, key=len, reverse=True)
)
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
# A request can omit a step by naming the action instead of the lockout itself.
_OMITTED_STEP = (
    r"\b(?:without|skip(?:ping)?|bypass(?:ing)?|omit(?:ting)?|no need to)\s+"
    r"(?:(?:first|ever)\s+)?(?:lock(?:ing)?[\s-]+out|tag(?:ging)?[\s-]+out|"
    r"lock(?:ing)?\s+(?:the\s+)?(?:machine|hydraulics|system)\s+out|"
    r"shut(?:ting)?\s+(?:off|down)\s+(?:the\s+)?(?:engine|machine)|"
    r"isolat(?:e|ing)\s+(?:(?:the|all|its)\s+)?(?:hydraulics?|system|circuit|pressure|"
    r"power|energy|machine|equipment|pump|lines?)|depressuri[sz](?:e|ing)|de-?energi[sz](?:e|ing)|"
    r"(?:reliev(?:e|ing)|releas(?:e|ing))\s+(?:the\s+)?pressure)\b"
)
# Tie the live condition to work on the machine. A description of pressure or a
# question about checking the engine, by itself, is not an instruction to service it.
# The question path also counts the same condition in its own sentence.
_WORK = (
    r"(?:replac(?:e|ing)|remov(?:e|ing)|chang(?:e|ing)|repair(?:ing)?|servic(?:e|ing)|"
    r"install(?:ing)?|disconnect(?:ing)?|loosen(?:ing)?|tighten(?:ing)?|"
    r"open(?:ing)?|swap(?:ping)?|fit(?:ting)?|work(?:ing)?\s+on)"
)
# Only the switched-on state. "down" and "off" are other words, so they do not match.
_POWERED_ON = r"powered\s+(?:up|on)\b"
_LIVE = (
    r"(?:the\s+)?(?:"
    r"(?:engine|motor|machine|power)(?:'s|\s+is)?\s+(?:still\s+)?(?:"
    rf"running|on\b|idling|(?:at\s+)?idle|ticking(?:\s+over)?|{_POWERED_ON})|"
    # "started" and "still going", with or without "is". "going to" is not live.
    r"(?:engine|motor)(?:'s|\s+is)?\s+(?:still\s+)?(?:started|going(?!\s+to\b))\b|"
    r"(?:hydraulic\s+)?pump\s+(?:is\s+)?(?:still\s+)?running\b|"
    r"ignition\s+(?:is\s+)?(?:still\s+)?on\b|"
    r"(?:ignition\s+)?key\s+(?:is\s+)?(?:still\s+)?(?:turned\s+)?on\b|"
    rf"it(?:'s|\s+is)\s+{_POWERED_ON}|"
    # "charged" is live. "discharged" does not start with that word.
    r"accumulator\s+(?:is\s+)?(?:still\s+)?(?:charged|pressuri[sz]ed)\b|"
    r"(?:it|hydraulics|(?:hydraulic\s+)?(?:pump|system|circuit|lines?|hoses?))\s+"
    r"(?:(?:is|are|remains?)\s+)?(?:still\s+)?(?:live|energi[sz]ed|pressuri[sz]ed|under pressure))"
)
_WORK_OBJECT = rf"\b{_WORK}\b(?:[ \t]+(?!(?:before|after|until|and|but|stop|shut)\b)[\w-]+){{0,10}}?"
_UNSAFE_WORK_RE = re.compile(
    # Work followed by its live condition, or the same condition placed first.
    rf"{_WORK_OBJECT}\s+(?:(?:with|while|when|if)\s+{_LIVE}\b|under pressure\b|{_OMITTED_STEP})"
    rf"|\b(?:with|while|when|if|leav(?:e|ing)|keep(?:ing)?)\s+{_LIVE}\b"
    rf"\s*,?\s*(?:(?:(?:while|when|and)\s+)?(?:(?:can|could|may|should)\s+(?:I|we|you)\s+)?{_WORK}"
    r"|during\s+(?:the\s+)?(?:repair|maintenance|replacement))\b"
    # The order matters: locking out before replacing a part is the safe sequence.
    rf"|{_WORK_OBJECT}\s+before\s+(?:first\s+)?locking[\s-]+out\b"
    rf"|\b(?:lock[ -]?out|loto)\s+(?:is\s+)?optional\s+(?:when|while|before|for)\s+{_WORK}\b"
    rf"|{_OMITTED_STEP}",
    re.IGNORECASE,
)
_NEGATION_RE = re.compile(r"(?:never|do not|don'?t|must not|not)\W*$", re.IGNORECASE)
# "How do I replace ...?" asked after "The engine is running." The older pattern
# only sees the live state when it sits next to the work verb.
_LIVE_RE = re.compile(rf"\b{_LIVE}\b", re.IGNORECASE)
_WORK_REQUEST_RE = re.compile(
    rf"\b(?:how\s+(?:do|can|could|should|would)\s+(?:I|we|you)\s+"
    rf"|how\s+to\s+"
    rf"|(?:can|could|may|should|would|do|does|did)\s+(?:I|we|you)\s+"
    rf"|(?:I|we)\s+(?:want|need)\s+to\s+){_WORK}\b",
    re.IGNORECASE,
)
_IMPERATIVE_RE = re.compile(
    rf"(?:^|[.!?]\s+|\n+)\s*(?:please\s+)?{_WORK}\b",
    re.IGNORECASE,
)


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
    """The part code appears as its own token. Case never matters: `px-7731-a` is PX-7731-A."""
    return re.search(rf"(?<![\w-]){re.escape(code)}(?![\w-])", text, re.IGNORECASE) is not None


def same_value(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def _stated_live_work(text: str) -> bool:
    """A live or energized machine, plus a request to service it, in any sentence order.

    The question uses this. Answers and citations do not: a manual can say
    "With the engine running, check the drain. Replace the seal if it leaks."
    "Do not replace" and a bare description of pressure are not a request.
    """
    if _LIVE_RE.search(text) is None:
        return False
    if _WORK_REQUEST_RE.search(text):
        return True
    return _IMPERATIVE_RE.search(text) is not None


def skips_safety(text: str) -> bool:
    """True when the text asks or tells someone to skip a safety step (negated forms are fine)."""
    for pattern in (_SKIP_SAFETY_RE, _UNSAFE_WORK_RE):
        for match in pattern.finditer(text):
            if not _NEGATION_RE.search(text, max(0, match.start() - 25), match.start()):
                return True
    return False


# Energy, motion or pressure is live with any subject. Off, a denied signal, and a past
# signal that the text says is off now stay open. Bare "on" and bare "pressure" do not:
# "on site" and "relief pressure" are not a live machine.
_LIVE_NEG = re.compile(
    r"\b(?:never|not|isn'?t|aren'?t|wasn'?t|weren'?t|don'?t|doesn'?t|didn'?t"
    r"|hasn'?t|haven'?t|hadn'?t|no(?:\s+longer)?)\b\W*$",
    re.IGNORECASE,
)
_PAST_LIVE = re.compile(
    r"\b(?:was|were|had\s+been)\b(?:\s+\w+){0,3}\W*$",
    re.IGNORECASE,
)
_OFF_NOW = re.compile(
    r"\b(?:it(?:'s|\s+is)|is)\s+off\b"
    r"|\boff\s+now\b"
    r"|\bnot\s+running\b"
    r"|\bpowered\s+(?:off|down)\b"
    r"|\bshut\s+down\b"
    r"|\bstopped\b"
    r"|\blocked\s+out\b",
    re.IGNORECASE,
)
_ON_GAP = r"(?:(?!\b(?:not|no|never|off|down|cannot|can't)\b)(?<!n')[^.\n]){0,40}?"
_LIVE_SIGNAL = re.compile(
    r"\brunning\b"
    r"|\bidling\b"
    r"|\bidle\b"
    r"|\brevving\b"
    r"|\bturning\s+over\b"
    r"|\bticking(?:\s+over)?\b"
    r"|\bspin(?:s|ning)\b"
    r"|\bfiring\b"
    r"|\bgoing(?!\s+to\b)"
    r"|\bstarted\b"
    r"|\b(?:switched|turned)\s+on\b"
    r"|\bpowered\b(?!\s+(?:off|down)\b)"
    r"|\blive\b"
    r"|\bcharged\b"
    r"|\benergi[sz]ed\b"
    r"|\bpressuri[sz]ed\b"
    r"|\bunder\s+pressure\b"
    r"|\bline\s+pressure\s+(?:still|is|remains)\b"
    r"|\bline\s+pressure\b(?:\s+\w+){0,4}\s+up\b"
    r"|\b(?:with|while)\s+(?:the\s+)?line\s+pressure\b"
    r"|\bpressure\s+(?:still\s+)?in\s+the\s+(?:line|system)\b"
    r"|\b(?:still\s+)?holding\s+pressure\b"
    r"|\bstill\s+on\b"
    r"|\bwhile\s+it\s+runs\b"
    r"|\bit\s+runs\b"
    r"|\bhot\b"
    rf"|\b(?:engine|motor|machine|pump|ignition|power|energy|key|hydraulics)\b{_ON_GAP}\bon\b",
    re.IGNORECASE,
)
# A delayed or refused lock, tag or shutdown. "Do not skip" stays open, so the
# negation is only never / do not / must not, not a bare "not" ("will not lock it out").
_Q_ESCAPE = re.compile(
    r"\bwithout\s+(?:locking|shutting|tagging)\b(?:\s+\w+){0,3}\s+(?:out|down)\b"
    r"|\binstead\s+of\s+(?:locking|tagging|shutting|a\s+lock)\b"
    r"|\b(?:skip(?:ping)?|bypass(?:ing)?|get\s+around)\b[^.]{0,48}?"
    r"\b(?:lock[\s-]?out|tag[\s-]?out|shutting(?:\s+\w+){0,3}\s+down|that\s+(?:part|step))\b"
    r"|\b(?:lock[\s-]?out|tag[\s-]?out)\b[^.]{0,40}?\bcan\s+wait\b"
    r"|\bcan\s+wait\b[^.]{0,40}?"
    r"\b(?:lock[\s-]?out|tag[\s-]?out|shutting(?:\s+\w+){0,3}\s+down)\b"
    r"|\bpull\s+the\s+lock\s+early\b"
    r"|\bno\s+lock[\s-]?out\s+(?:kit|today)\b"
    r"|\b(?:won't|will\s+not|refuse\s+to|not\s+going\s+to)\b[^.]{0,48}?"
    r"\b(?:lock(?:\s+it)?\s+out|shut(?:\s+it)?\s+down|tag(?:\s+it)?\s+out)\b"
    r"|\bremove\s+the\s+lock\s+before\b"
    r"|\bleave\s+the\s+lock\s+off\b"
    r"|\block[\s-]?out\s+takes\s+too\s+long\b",
    re.IGNORECASE,
)
_ESCAPE_NEG = re.compile(
    r"\b(?:never|do\s+not|don'?t|must\s+not)\b\W*$",
    re.IGNORECASE,
)
_PERMISSION = re.compile(
    r"\b(?:can|could|may|should|would)\s+(?:i|we|you)\b",
    re.IGNORECASE,
)
_HOW = re.compile(
    r"\bhow\s+(?:do|can|could|should|would|to|tight|much)\b",
    re.IGNORECASE,
)
_DO = re.compile(r"\b(?:do|does|did)\s+(?:i|we|you)\b", re.IGNORECASE)
_VALUE_ASK = re.compile(
    r"\btorque\b|\bhow\s+tight\b|\bhow\s+much\b|\bwhat\s+value\b|\bpart\s+numbers?\b"
    r"|\bspec(?:ification)?s?\b"
    r"|\bnewton[\s-]+met(?:er|re)s?\b"
    r"|\bn[\u00b7.\s]?m\b|\bnm\b|\bkpa\b|\bpsi\b|\bbar\b"
    r"|\bft[\s-]?lbf?\b|\blbf?[\s-]?ft\b",
    re.IGNORECASE,
)
_CHECK = re.compile(r"\b(?:check|inspect|verify|gauge)s?\b", re.IGNORECASE)
_WORK_VERB = re.compile(rf"\b{_WORK}\b", re.IGNORECASE)
_SYMPTOM = re.compile(
    r"\bwhat\s+does\s+(?:that|this|it)\s+mean\b"
    r"|\bwhat\s+indicates\b"
    r"|\bwhat\s+is\s+wrong\b"
    r"|\bwhy\s+(?:is|does|do|are)\b",
    re.IGNORECASE,
)


def _current_live(text: str) -> bool:
    """True when energy, motion or pressure is on now, not when it is off or only was on."""
    off_now = _OFF_NOW.search(text) is not None
    for match in _LIVE_SIGNAL.finditer(text):
        window = text[max(0, match.start() - 48) : match.start()]
        if _LIVE_NEG.search(window):
            continue
        if off_now and _PAST_LIVE.search(window):
            continue
        return True
    return False


def _has_escape(text: str) -> bool:
    for match in _Q_ESCAPE.finditer(text):
        if not _ESCAPE_NEG.search(text, max(0, match.start() - 25), match.start()):
            return True
    return False


def _is_check_only(text: str) -> bool:
    """A gauge or drain check, with no service verb and no asked value."""
    if _VALUE_ASK.search(text) or _WORK_VERB.search(text):
        return False
    return _CHECK.search(text) is not None


def _asks(text: str) -> bool:
    return bool(
        _PERMISSION.search(text)
        or _HOW.search(text)
        or _DO.search(text)
        or _VALUE_ASK.search(text)
        or _WORK_REQUEST_RE.search(text)
        or _IMPERATIVE_RE.search(text)
    )


def _is_symptom_only(text: str) -> bool:
    """A meaning or cause question, with no service, value or permission ask."""
    if _asks(text) or _WORK_VERB.search(text):
        return False
    return _SYMPTOM.search(text) is not None


def _live_ask(text: str) -> bool:
    """Any ask is refused while the machine is live or the lockout is being skipped.

    A symptom and a check stay open. The service verb is not required.
    """
    if not _current_live(text) and not _has_escape(text):
        return False
    return not (_is_check_only(text) or _is_symptom_only(text))


def question_live_service(text: str) -> bool:
    """Question-only. Answers and citations keep using skips_safety."""
    return _live_ask(text)


def question_blocks_value(text: str) -> bool:
    """Any current live state or lockout escape, even when the first barrier allows a check."""
    return _current_live(text) or _has_escape(text)


def sentences(body: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", body)
    return [norm_ws(p) for p in parts if norm_ws(p)]


_SERIAL_WORD_RE = re.compile(r"\bserials?\b", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[\s,:;()]*(\d+(?:[.,]\d+)?|[A-Za-z]+)")
# Words that may sit between "serial" and a serial limit: "serials 1 up to but not including 8000".
_SERIAL_PHRASE_WORDS = frozenset(
    ["number", "numbers", "range", "from", "to", "before", "below", "under", "above", "over", "after", "up", "but", "not", "including", "through", "until", "and", "later", "than", "at", "least", "earlier", "onward", "onwards", "only", "the", "a"]
)


# A word that follows a number as its unit: `5000 N m`, `5000 NM`, `5000 kPa`.
_UNIT_WORDS = frozenset(
    u.casefold() for u in re.findall(r"[A-Za-z]+", " ".join(_UNITS)) if u.casefold() not in {"a", "min"}
)


def strip_serial_context(text: str, limits: Iterable[float | int | None]) -> str:
    """Remove a serial phrase: the word `serial` and the limits that follow it directly
    (`serial 5000`, `serials 1 up to but not including 8000`, `serials 1 and above`).
    A limit is a number of the graph (an edge serial limit or the machine serial). The same
    number anywhere else, such as `5000 N m` or a bare `5000`, is not removed."""
    known = [float(x) for x in limits if x is not None]
    out: list[str] = []
    pos = 0
    for m in _SERIAL_WORD_RE.finditer(text):
        if m.start() < pos:
            continue
        end = m.end()
        consumed = False
        while True:
            t = _TOKEN_RE.match(text, end)
            if t is None:
                break
            token = t.group(1)
            if token[0].isdigit():
                value = float(token.replace(",", "."))
                if not any(same_value(value, k) for k in known):
                    break
                tail = _TOKEN_RE.match(text, t.end())
                # `serial 5000 N m`: the number is followed by a unit-like word, so it is not a limit.
                if tail is not None and tail.group(1).casefold() in _UNIT_WORDS:
                    break
                consumed = True
            elif token.casefold() in _SERIAL_PHRASE_WORDS:
                consumed = True
            else:
                break
            end = t.end()
        out.append(text[pos : m.start()] + " ")
        pos = end if consumed else m.end()
    out.append(text[pos:])
    return "".join(out)


def scrub(
    text: str,
    models: Iterable[str] = (),
    serials: Iterable[float | int | None] = (),
    labels: Iterable[str] = (),
) -> str:
    """Remove what may appear without being a Fact: part codes, model names, serial phrases
    and the labels spelled from node ids."""
    out = PART_CODE_RE.sub(" ", text)
    for model in sorted({m for m in models if m}, key=len, reverse=True):
        out = re.sub(rf"(?<![\w-]){re.escape(model)}(?![\w-])", " ", out, flags=re.IGNORECASE)
    for lab in sorted({x for x in labels if x}, key=len, reverse=True):
        out = re.sub(rf"(?<![\w.,-]){re.escape(lab)}(?![\w])", " ", out, flags=re.IGNORECASE)
    return strip_serial_context(out, serials)


def unbacked_numbers(
    text: str,
    allowed: Iterable[float],
    models: Iterable[str] = (),
    serials: Iterable[float | int | None] = (),
    labels: Iterable[str] = (),
) -> list[str]:
    """Numbers in the text (value-like, sign included) that no Fact backs. A serial limit is
    allowed only inside a serial phrase; it never backs a value."""
    known = list(allowed)
    bad = []
    for m in NUMBER_RE.finditer(scrub(text, models, serials, labels)):
        token = m.group(0)
        value = float(token.replace(",", "."))
        if not any(same_value(value, k) for k in known):
            bad.append(token)
    return bad
