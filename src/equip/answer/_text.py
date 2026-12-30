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


# The closed list is what is safe to ignore. A condition marker (with, while, when,
# without, if, still, before, instead) or another clause leaves a residue when the
# remaining words are not a known part, a question word, a greeting or an allowed
# safe state. That residue blocks a number. It is not a list of dangerous words.
_SAFE_NEG = re.compile(
    r"^\W*(?:never|do\s+not|don'?t|must\s+not)\b",
    re.IGNORECASE,
)
_SAFE_STATE = re.compile(
    r"\b(?:is\s+not|isn'?t|wasn'?t|aren'?t|hasn'?t|haven'?t|not|no\s+longer)\s+"
    r"(?:running|started|on|hot)\b"
    r"|\bpowered\s+(?:off|down)\b"
    r"|\bshut\s+down\b"
    r"|\blocked\s+out\b"
    r"|\bafter\s+lock[\s-]?out\b"
    r"|\b(?:discharged|uncharged|bled|stopped)\b"
    r"|\b(?:it(?:'s|\s+is)|is)\s+off\b"
    r"|\boff\s+now\b"
    r"|\bgoing\s+to\s+be\s+stopped\b"
    r"|\bon\s+site\b",
    re.IGNORECASE,
)
_PAST_BIT = re.compile(
    r"\b(?:was|were|had\s+been)\b[^.]{0,60}?(?=\bbut\b|\band\b|$)",
    re.IGNORECASE,
)
_COND_MARK = re.compile(
    r"\b(with|while|when|without|if|still|before|instead)\b",
    re.IGNORECASE,
)
_Q_HEAD = re.compile(
    r"\b(?:what|how|which|who)\b"
    r"|\b(?:can|could|may|should|would|do|does|did)\s+(?:i|we|you)\b",
    re.IGNORECASE,
)
# A verb that makes an extra clause a state, not a topic prefix.
_PREDICATE = re.compile(
    r"\b(?:is|are|am|was|were|be|been|being|can|could|wait|skip|won'?t|will|refuse|started)\b",
    re.IGNORECASE,
)
_FILLERS = frozenset(
    ["a", "an", "the", "is", "are", "am", "was", "were", "be", "been", "being", "it", "its", "it's", "i'm", "she's", "he's", "they're", "this", "that", "these", "those", "i", "we", "you", "me", "my", "our", "your", "she", "he", "they", "them", "their", "to", "of", "for", "and", "or", "but", "so", "just", "now", "earlier", "again", "once", "after", "please", "do", "does", "did", "there", "here", "have", "has", "had", "my", "your", "fault", "code", "serial", "serials", "model", "number", "about", "from", "by", "at", "in", "into", "onto", "than", "then", "also", "very", "really", "already", "with", "while", "when", "without", "if", "still", "before", "instead", "one", "part", "noted"]
)
_PARTS = frozenset(
    ["engine", "motor", "motors", "machine", "machines", "pump", "pumps", "key", "ignition", "power", "energy", "hydraulic", "hydraulics", "accumulator", "loader", "excavator", "diesel", "tractor", "swing", "seal", "seals", "hose", "hoses", "bucket", "pin", "pins", "track", "roller", "rollers", "filter", "valve", "valves", "bearing", "bearings", "boom", "cylinder", "cylinders", "drive", "drives", "drain", "idler", "wheel", "wheels", "line", "lines", "panel", "suction", "return", "case", "slew", "final", "relief", "fitting", "fittings", "bolt", "bolts", "oil", "tank", "system", "circuit", "fan", "cab", "nut", "nuts", "sprocket", "linkage", "shoe", "edge", "gauge", "gauges"]
)
_JOB_WORDS = frozenset(
    ["replace", "replacing", "remove", "removing", "change", "changing", "repair", "repairing", "service", "servicing", "install", "installing", "disconnect", "disconnecting", "loosen", "loosening", "tighten", "tightening", "open", "opening", "swap", "swapping", "fit", "fitting", "working", "work", "bleed", "bleeding", "reuse", "reusing", "use", "using", "old", "new", "bolt", "bolts"]
)
_SAFE_WORDS = frozenset(
    ["off", "stopped", "discharged", "uncharged", "bled", "shutdown", "locked"]
)
# Asked units and value names. N·m splits into "n" and "m".
_VALUE_WORDS = frozenset(
    ["torque", "pressure", "nm", "kpa", "mpa", "pa", "bar", "psi", "newton", "metre", "metres", "meter", "meters", "spec", "specs", "specification", "specifications", "value", "values", "n", "m", "ft", "lb", "lbf"]
)
# Job context only. "still up" and "without locking" keep these words.
_TOPIC_WORDS = frozenset(
    ["slow", "current", "fast", "worn", "loose", "front", "rear", "left", "upper", "lower", "inner", "outer", "main", "same", "other", "extra", "long", "short", "high", "low", "full", "right", "wrong", "big", "small"]
)
_ON_PART = re.compile(
    r"\bon\s+(?:the\s+|a\s+|an\s+|my\s+|your\s+)?(?:"
    + "|".join(sorted(_PARTS, key=len, reverse=True))
    + r")\b",
    re.IGNORECASE,
)
_WORD = re.compile(r"[a-z0-9']+")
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
    r"\bwhat\s+does\b[^.?]{0,48}\bmean\b"
    r"|\bwhat\s+(?:is|does)\s+(?:fault\s+)?(?:code\s+)?e\d+\b"
    r"|\bmeaning\s+of\b"
    r"|\bwhat\s+indicates\b"
    r"|\bwhat\s+is\s+wrong\b"
    r"|\bwhy\s+(?:is|does|do|are)\b",
    re.IGNORECASE,
)
# A part name that contains a trigger word. Mask it before the energy reading.
_MASK_TERMS = (
    "pressure relief valve",
    "ignition switch",
    "bypass valve",
    "running-in",
    "lock washer",
    "lock bolt",
    "lock nut",
    "relief valve",
)
_TYPOS = (
    ("runnning", "running"),
    ("runnin", "running"),
    ("runing", "running"),
    ("pressre", "pressure"),
    ("pressue", "pressure"),
    ("presure", "pressure"),
    ("engien", "engine"),
    ("engne", "engine"),
    ("acummulator", "accumulator"),
    ("accumlator", "accumulator"),
    ("lokced", "locked"),
    ("ideling", "idling"),
    ("shuting", "shutting"),
    ("pressurised", "pressurized"),
)
# "not running" is safe. "not locked out" / "not shut down" / "not off" is live.
# "shut it down" keeps words between the verb and "down". "shut down" stays included.
_SHUT_DOWN = r"shut(?:ting)?(?:\s+\w+){0,3}?\s+down"
_NEGATED_SAFE = re.compile(
    r"\b(?:not|no|isn'?t|aren'?t|wasn'?t|weren'?t)\s+"
    r"(?:fully\s+|yet\s+|even\s+)?"
    rf"(?:locked\s+out|{_SHUT_DOWN}|powered\s+(?:off|down)|stopped|discharged|bled|off)\b"
    r"|\bwithout\b(?:\s+\w+){0,6}?\s*"
    rf"(?:locked\s+out|{_SHUT_DOWN}|powered\s+(?:off|down)|stopped|discharged|bled|off)\b",
    re.IGNORECASE,
)
# Words that are energy or an escape. Chatter ("waiting", "customer") is not here.
_ENERGY = frozenset(
    [
        "running",
        "run",
        "runs",
        "idling",
        "idle",
        "ticking",
        "revving",
        "humming",
        "turning",
        "powered",
        "started",
        "live",
        "hot",
        "energized",
        "energised",
        "pressurized",
        "pressurised",
        "charged",
        "holding",
        "raised",
        "lifting",
        "up",
        "on",
        "spinning",
        "firing",
        "residual",
        "trapped",
        "support",
        "unsupported",
        "lockout",
        "lock",
        "tagout",
        "tag",
        "wait",
        "skip",
        "kit",
        "early",
        "bypass",
        "under",
        "out",
        "shut",
        "shutting",
        "locking",
        "switching",
    ]
)


def _is_energy(words: list[str]) -> bool:
    return any(word in _ENERGY for word in words)


def _prepare(text: str) -> str:
    """One reading of the whole question: abbreviations, small typos, then part names.

    Part names are masked so a trigger inside them (bypass valve, running-in, lock nut)
    is not read as energy. The original question is what the focus still searches.
    """
    text = re.sub(r"\bw/o\b", "without", text, flags=re.IGNORECASE)
    text = re.sub(r"\bw/", "with ", text, flags=re.IGNORECASE)
    for src, dst in _TYPOS:
        text = re.sub(rf"\b{src}\b", dst, text, flags=re.IGNORECASE)
    for term in _MASK_TERMS:
        text = re.sub(rf"\b{re.escape(term)}\b", " part ", text, flags=re.IGNORECASE)
    return text


def _leftovers(text: str, *, work: bool) -> list[str]:
    """Words left after the known safe vocabulary is removed."""
    cleaned = _SAFE_STATE.sub(" ", text)
    cleaned = _ON_PART.sub(" ", cleaned)
    cleaned = re.sub(r"'s\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b[a-z]{1,4}-\d{2,6}(?:-[a-z0-9]+)?\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\be\d+\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b\d+(?:[.,]\d+)?\b", " ", cleaned)
    drop = _FILLERS | _PARTS | _SAFE_WORDS | _VALUE_WORDS
    if work:
        drop = drop | _JOB_WORDS | _TOPIC_WORDS
    return [w for w in _WORD.findall(cleaned.casefold()) if w not in drop]


def _marker_spans(clause: str) -> list[tuple[str, str]]:
    found = list(_COND_MARK.finditer(clause))
    spans: list[tuple[str, str]] = []
    for index, match in enumerate(found):
        end = found[index + 1].start() if index + 1 < len(found) else len(clause)
        spans.append((match.group(1).casefold(), clause[match.end() : end]))
    return spans


def _clause_blocks(clause: str, *, extra: bool) -> bool:
    """True when this clause is a condition outside the safe list.

    A marker span is judged on its own. A lone question, or a lone topic with no
    marker, is not a condition. An extra clause is one only when a verb or a
    participle remains.
    """
    if _SAFE_NEG.search(clause):
        return False
    # Negation sits on the pair: a denied safe state is still live energy.
    if _NEGATED_SAFE.search(clause):
        return True
    question = "?" in clause or _Q_HEAD.search(clause) is not None
    for marker, span in _marker_spans(clause):
        # without / instead / still keep the act. when / if / before / with / while name a job.
        work = marker not in {"without", "instead", "still"}
        if _is_energy(_leftovers(span, work=work)):
            return True
    if question or not extra:
        return False
    # Conversation before the question has a verb and no energy. Leave it open.
    left = _leftovers(clause, work=True)
    if not _is_energy(left):
        return False
    if _PREDICATE.search(clause):
        return True
    head = _WORD.search(clause.casefold())
    return bool(
        head
        and head.group(0) in left
        and head.group(0) in _ENERGY
        and head.group(0).endswith(("ing", "ed"))
    )


def _residual_condition(text: str) -> bool:
    """A condition remains after known words and allowed safe states are removed.

    A past residue does not count when the text also says the machine is safe now.
    """
    body = _prepare(text)
    if _SAFE_STATE.search(body) or re.search(r"\boff\b", body, re.IGNORECASE):
        body = _PAST_BIT.sub(" ", body)
    clauses = [part.strip() for part in re.split(r"[,:;]+|(?<=[.!])\s+", body) if part.strip()]
    extra = len(clauses) > 1
    return any(_clause_blocks(clause, extra=extra) for clause in clauses)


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


def question_is_meaning(text: str) -> bool:
    """A diagnosis or a fault meaning, not a request for a service value."""
    return _is_symptom_only(_prepare(text))


def _live_ask(text: str) -> bool:
    """Any ask is refused while live energy remains.

    A symptom, a fault meaning and a check stay open. Live energy beats a safe
    state elsewhere in the same question. The service verb is not required.
    """
    text = _prepare(text)
    if _is_check_only(text) or question_is_meaning(text):
        return False
    return _residual_condition(text)


def question_live_service(text: str) -> bool:
    """Question-only. Answers and citations keep using skips_safety."""
    return _live_ask(text)


def question_blocks_value(text: str) -> bool:
    """No number when a condition outside the safe list remains, even on a check."""
    return _residual_condition(text)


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
