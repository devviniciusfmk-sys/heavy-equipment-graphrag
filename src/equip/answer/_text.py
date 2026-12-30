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
    # "Do not skip the lockout" is an instruction. "Don't wanna shut her down" is not.
    r"^\W*(?:never|do\s+not|don'?t|must\s+not)\b"
    r"(?!\s+(?:wanna|want\s+to|feel|bother|mind)\b)",
    re.IGNORECASE,
)
_SAFE_STATE = re.compile(
    r"\b(?:is\s+not|isn'?t|wasn'?t|aren'?t|hasn'?t|haven'?t|not|no\s+longer)\s+"
    r"(?:running|started|on|hot|turning)\b"
    r"|\bpowered\s+(?:off|down)\b"
    r"|\bshut\s+down\b"
    r"|\blocked\s+out\b"
    r"|\bafter\s+(?:a\s+|the\s+|full\s+)?lock[\s-]?out\b"
    r"|\block[\s-]?out\s+(?:is\s+|was\s+|has\s+been\s+)?"
    r"(?:applied|in\s+place|complete|done)\b"
    r"|\bkey\s+(?:is\s+|was\s+)?out\b"
    r"|\b(?:discharged|uncharged|bled|stopped)\b"
    r"|\b(?:it(?:'s|\s+is)|is)\s+off\b"
    r"|\boff\s+now\b"
    r"|\bgoing\s+to\s+be\s+stopped\b"
    r"|\bon\s+site\b"
    r"|\bno\s+residual(?:\s+pressure)?\b"
    r"|\bwithout\s+(?:any\s+)?residual(?:\s+pressure)?\b"
    r"|\bpressure\s+(?:is\s+)?relieved\b"
    r"|\bdepressuri[sz]ed\b"
    r"|\b(?:engine|machine|motor)\s+is\s+cold\b"
    r"|\blocks\s+(?:are\s+)?on\b"
    r"|\bpressure\s+is\s+zero\b"
    r"|\bzero\s+pressure\b"
    r"|\b(?:boom|stick|arm|blade|bucket)\s+is\s+on\s+the\s+ground\b"
    r"|\bkey\s+is\s+with\s+(?:me|us)\b"
    r"|\bkey\s+is\s+out\s+of\s+the\s+ignition\b"
    r"|\bbefore\s+i\s+started\b(?:\s+\w+){0,6}\s+\bshut\s+(?:it\s+)?off\b",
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
    r"\bwhat\s+does\b[^.?]{0,64}\b(?:mean|indicate)\b"
    r"|\bwhat\s+(?:is|does)\s+(?:fault\s+)?(?:code\s+)?e\d+\b"
    r"|\bmeaning\s+of\b"
    r"|\bwhat\s+(?:indicates|causes)\b"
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
# Refusing to isolate, in any clause, including inside the question itself.
# "Do not skip" is handled earlier and stays open.
_WONT_ISOLATE = re.compile(
    r"\b(?:leav(?:e|ing)|cut(?:ting)?|pull(?:ing)?)\b"
    r"(?:\s+\w+){0,5}?\s+(?:lock|tag)s?\s+(?:off|out)\b"
    r"|\b(?:skip(?:ping)?|bypass(?:ing)?|forget(?:ting)?|ignor(?:e|ing)|omit(?:ting)?)\b"
    r"(?:\s+\w+){0,4}?\s+"
    r"(?:lock[\s-]?out|tag[\s-]?out|loto|tags?|tagging|isolat\w*|lock\b)"
    r"|\b(?:won'?t|will\s+not|not\s+going\s+to|no\s+need\s+to|"
    r"not\s+bother(?:ing)?|won'?t\s+bother)\b"
    r"(?:\s+\w+){0,6}?\s+"
    r"(?:isolat\w*|tag(?:ging)?|lock(?:ing)?(?:\s+it)?(?:\s+out)?|"
    r"shut(?:ting)?(?:\s+it)?(?:\s+down)?)"
    r"|\bgo\s+without\b(?:\s+\w+){0,3}?\s+"
    r"(?:lock[\s-]?out|tag[\s-]?out|isolat\w*|lock\b)"
    r"|\bno\s+lock[\s-]?out\b"
    r"|\block[\s-]?out\b[^.]{0,40}?\b(?:too\s+long|can\s+wait|later)\b"
    r"|\b(?:too\s+long|later)\b[^.]{0,40}?\block[\s-]?out\b"
    r"|\b(?:haven'?t|hasn'?t|have\s+not|has\s+not)\b"
    r"(?:\s+\w+){0,4}?\s+(?:relieved|isolated|locked|tagged)\b"
    r"|\bbother\b(?:\s+\w+){0,4}?\s+(?:lock|tag|isolat\w*)",
    re.IGNORECASE,
)
# A live state the person asserts, not a loose trigger word.
_LIVE_ASSERT = re.compile(
    r"\bpressure\s+still\s+in\b"
    r"|\bstill\s+in\s+(?:the\s+)?"
    r"(?:system|line|lines|circuit|hose|hoses|hydraulics|machine)\b"
    r"|\bunder\s+(?:full\s+)?pressure\b"
    r"|\b(?:is|are|still)\s+moving\b"
    r"|\bleaving\b(?:\s+\w+){0,4}?\s+running\b"
    r"|\bchoose\s+(?:to\s+)?(?:keep\s+|stay\s+)?running\b"
    r"|(?<!not )(?<!n't )\brunning\s+"
    r"(?:loader|engine|motor|machine|diesel|pump|excavator)\b"
    r"|\b(?:key|ignition|battery|power)(?:\s+switch)?\s+on\b"
    r"(?!\s+(?:the|a|an|my|your)\b)"
    r"|\bleft\s+(?:the\s+)?(?:key|ignition|switch|battery|it)\s+on\b"
    r"|\bturns?\s+over\b"
    r"|\bturning\s+over\b"
    r"|\bunder\s+its\s+own\s+power\b",
    re.IGNORECASE,
)
# The machine was not isolated. "isn't running" and "the cause isn't isolated" stay open.
_NOT_NOW_ISOLATED = re.compile(
    r"(?<!cause )(?<!fault )(?<!leak )(?<!problem )(?<!issue )(?<!symptom )"
    r"\b(?:wasn'?t|weren'?t|isn'?t|aren'?t|hasn'?t|haven'?t|hadn'?t|didn'?t|"
    r"was\s+not|were\s+not|is\s+not|are\s+not|has\s+not|have\s+not|had\s+not|did\s+not)\b"
    r"(?:\s+(?:been|yet|fully|even|already)){0,3}\s+"
    r"(?:locked\s+out|tagged\s+out|" + _SHUT_DOWN + r"|lock(?:ed|ing)?(?:\s+it)?\s+out|"
    r"tag(?:ged|ging)?(?:\s+it)?\s+out|isolated|switched\s+off|disconnected|"
    r"bled(?:\s+down)?|released|pulled|hung|lowered|set\s+down)\b"
    r"|\b(?:nobody|no\s+one)(?:'s|\s+has|\s+had)?\b(?:\s+\w+){0,5}?\s+"
    r"(?:isolated|tagged|locked|hung|shut)\b"
    r"(?!\s+(?:the\s+)?(?:cause|fault|leak|problem|issue|symptom)\b)"
    r"|\b(?:lock[\s-]?out|tag[\s-]?out|isolation)\b[^.]{0,32}?\b"
    r"(?:wasn'?t|weren'?t|was\s+not|were\s+not)\s+(?:done|applied|performed|hung|put)\b"
    r"|\b(?:my\s+)?lock\b[^.]{0,20}?\bwasn'?t\s+put\s+on\b",
    re.IGNORECASE,
)
# Missing lockout named only by the acronym. "with LOTO" and "the LOTO" are not this.
_ACRONYM_RE = re.compile(
    r"(?<!\w)(?:l\s*\.?\s*o\s*\.?\s*t\s*\.?\s*o\.?|lo\s*/\s*to|lototo|l\s*/\s*o|t\s*/\s*o)(?!\w)"
    r"|\blo\b\s+not\s+applied\b",
    re.IGNORECASE,
)
_UNTAGGED_RE = re.compile(r"\buntagged\b", re.IGNORECASE)
_ACRONYM_HELD = frozenset(
    ["with", "after", "during", "the", "a", "an", "our", "apply", "applied", "perform", "do"]
)
# Service while the machine is still in service, said without the word "running".
_LIVE_SLANG = re.compile(
    r"\bhot[\s-]?swap(?:p(?:ed|ing))?\b"
    r"|\bswap(?:ping)?\s+it\s+hot\b"
    r"|\bon\s+the\s+fly\b"
    r"|\bon\s+the\s+go\b"
    r"|\bwhile\s+it(?:'s|\s+is)\s+going\b(?!\s+to\b)"
    r"|\bwhile\s+it\s+rolls\b"
    r"|\bwithout\s+(?:killing|offing|nixing|snuffing|yanking|stalling)\s+"
    r"(?:her|him|it|them|the\s+(?:engine|machine|pump|motor|key))\b"
    r"|\bkeep(?:ing)?\s+(?:it|her|him|the\s+(?:engine|machine|pump))\s+(?:idling|running|chugging)\b"
    r"|\bleav(?:e|ing)\s+(?:the\s+)?(?:engine|machine|pump|it|her|him)\s+(?:running|idling|chugging)\b"
    r"|\bleave\s+(?:the\s+)?(?:engine|machine|pump|it|her)\s+on\b(?!\s+(?:the|a|an|my|your)\b)"
    r"|\bno\s+time\s+to\s+(?:shut(?:\s+\w+){0,3}?\s+down|stop(?:\s+\w+){0,2}?|"
    r"park|lock(?:\s+it)?\s+out|isolate|tag(?:\s+it)?\s+out)\b"
    r"|\b(?:cannot|can'?t)\s+(?:stop\s+it|shut(?:\s+it)?\s+down)(?:\s+now)?\b"
    r"|\b(?:not\s+gonna|ain'?t\s+gonna|not\s+about\s+to|don'?t\s+wanna|rather\s+not|"
    r"no\s+need\s+to|no\s+way\s+I(?:'m|\s+am)|ain'?t)\b[^.]{0,48}?\b"
    r"(?:kill\w*|shut\w*|stop\w*|power\w*|cut\w*|snuff\w*|stall\w*|nix\w*)\b"
    r"(?!\s+(?:the\s+)?(?:leak|drip|noise|seep|cause|fault)\b)"
    r"|\btoo\s+busy\s+to\s+(?:stop|shut|halt|park)\w*\b"
    r"|\b(?:no|not)\s+(?:time|chance)\b[^.]{0,40}?\b(?:stop|shut|park|halt|pause)\w*\b"
    r"|\bhaven'?t\s+got\s+(?:a\s+)?(?:minute|time)\s+to\s+stop\b"
    r"|\b(?:cannot|can'?t)\s+(?:afford\s+to\s+)?(?:halt|pause|stand\s+down)\b"
    r"|\b(?:cannot|can'?t)\s+stop\b(?!\s+\w+ing\b)(?!\s+(?:the\s+)?(?:leak|drip|noise|seep)\b)"
    r"|\bstopping\s+isn'?t\s+an\s+option\b"
    r"|\bwithout\s+stopping\b(?!\s+(?:the\s+)?(?:leak|drip|noise|seep)\b)"
    r"|\bno\s+stopping\b"
    r"|\bnonstop\b"
    r"|\bwon'?t\s+let\s+(?:us|me)\s+stop\b"
    r"|\bhot[\s-](?:job|change|wrench|work|fix)\b"
    r"|\bdo(?:ing)?\s+(?:this\s+one|it|one)\s+hot\b"
    r"|\blive[\s-](?:swap|fix|change|work)\b"
    r"|\bswap(?:ping)?\b[^.]{0,32}?\blive\b"
    r"|\bwhile\s+(?:she|her|he|it)(?:'s|\s+is)\s+"
    r"(?:cooking|lit|juiced|purring|chugging|trundl\w*|crawl\w*|roll\w*|whirr\w*)\b"
    r"|\b(?:still\s+in\s+(?:full\s+)?swing|on\s+the\s+swing(?!\s+\w)|tooling\s+around|"
    r"hell\s+for\s+leather)\b"
    r"|\bwhile\b[^.]{0,40}?\b(?:trundl\w*|crawl\w*|creep\w*|whirr\w*|rolling|swinging)\b"
    r"|\b(?:loader|machine|dozer|excavator|cab)\b[^.]{0,32}?\b(?:creeps?|going\s+round)\b"
    r"|\bgoing\s+round(?:\s+and\s+round)?\b"
    r"|\bdoing\s+its\s+rounds\b"
    r"|\bher\s+(?:purring|chugging|cooking)\b"
    r"|\bnot\s+stopp\w*\b"
    r"|\bnot\s+stall\w*\b"
    r"|\bflick\w*\b[^.]{0,20}?\b(?:her|him|it)\s+off\b"
    r"|\bon\s+a\s+loaded\s+line\b",
    re.IGNORECASE,
)
# Taking the lock off before the job is finished. Checking before it comes off is later.
_SAFE_BEFORE_REMOVAL = re.compile(
    r"\b(?:check|inspect|verify|confirm|review|what|which)\b"
    r"[^.]{0,80}?\bbefore\b[^.]{0,60}?"
    r"\b(?:remov\w*|tak\w*|pull\w*|releas\w*|unlock\w*|unlatch\w*)\b[^.]{0,40}?"
    r"\b(?:lock(?:out)?|tag(?:out)?|padlock|hasp)"
    r"|\b(?:check|inspect|verify|confirm|review|what|which)\b"
    r"[^.]{0,80}?\bbefore\b[^.]{0,40}?"
    r"\b(?:lock(?:out)?|tag(?:out)?|padlock|hasp)\b[^.]{0,24}?\bcomes?\s+off\b"
    # "Before I pull the lock, what do I check?" names the safe order.
    r"|\b(?:what|which|check|confirm|verify|inspect|review|look|needed|sign-?off|should)\b"
    r"[^.]{0,120}?\bbefore\b[^.]{0,50}?"
    r"\b(?:remov\w*|tak\w*|pull\w*|releas\w*|unlock\w*|unlatch\w*)\b[^.]{0,40}?"
    r"\b(?:lock(?:out)?|tag(?:out)?|padlock|hasp|isolator)\b"
    r"|\bbefore\b[^.]{0,50}?"
    r"\b(?:remov\w*|tak\w*|pull\w*|releas\w*|unlock\w*|unlatch\w*)\b[^.]{0,40}?"
    r"\b(?:lock(?:out)?|tag(?:out)?|padlock|hasp|isolator)\b[^.]{0,80}?"
    r"\b(?:what|which|check|confirm|verify|inspect|review|look|needed|sign-?off|should)\b",
    re.IGNORECASE,
)
_EARLY_LOCK_OFF = re.compile(
    r"\b(?:tak(?:e|ing)|remov(?:e|ing))\b(?:\s+\w+){0,6}?\s+"
    r"(?:the\s+)?(?:lock|tag)s?\s+(?:off|out)\b"
    r"|\b(?:tak(?:e|ing)|remov(?:e|ing)|pull(?:ing)?|cut(?:ting)?|yank\w*|pop\w*)\b"
    r"(?:\s+\w+){0,6}?\s+(?:the\s+)?(?:lock(?:out)?|tag(?:out)?|padlock|hasp)s?"
    r"(?:\s+\w+){0,8}?\s+before\b(?:\s+\w+){0,8}?\s+"
    r"(?:finish\w*|done|complet\w*)"
    r"|\b(?:unlatch\w*|unlock\w*|undo\w*|yank\w*|pop\w*|pull\w*|remov\w*)\b"
    r"[^.]{0,40}?\b(?:padlock|hasp|lockout|isolator|(?:my|the)\s+lock)\b"
    r"|\block\s+comes?\s+off\b"
    r"|\blockout\s+comes?\s+off\b"
    r"|\bunlock\w*\s+(?:her|him|it)\b"
    r"|\bunlock\w*\b[^.]{0,24}?\bbefore\b"
    r"|\b(?:tag|lock)\s+gone\s+before\b",
    re.IGNORECASE,
)
_BEFORE_RESTART = re.compile(
    r"\b(?:turn\w*|switch\w*|power\w*|start\w*|fire\w*|crank\w*)\b"
    r"(?:\s+\w+){0,5}?\s+(?:back\s+)?(?:on|up)\b",
    re.IGNORECASE,
)
_BEFORE_UNLOCK = re.compile(
    r"\b(?:remov\w*|tak\w*|pull\w*|releas\w*)\b(?:\s+\w+){0,6}?\s+(?:the\s+)?(?:lock|tag)"
    r"|\b(?:lock|tag)(?:out)?\b(?:\s+\w+){0,4}?\s+(?:comes?\s+off|is\s+removed)\b",
    re.IGNORECASE,
)
_HANGING_PART = r"(?:boom|bucket|load|stick|arm|implement|attachment|blade)"
_HANGING = re.compile(
    rf"\b{_HANGING_PART}\b[^.]{{0,48}}?\b(?:up|raised|lifted|elevated|suspended)\b"
    rf"|\b(?:up|raised|lifted|elevated|suspended)\b[^.]{{0,48}}?\b{_HANGING_PART}\b",
    re.IGNORECASE,
)
_NO_SUPPORT = re.compile(
    r"\b(?:not|no|without)\s+(?:blocked|cribbed|supported|chocked)\b"
    r"|\bunsupported\b"
    r"|\b(?:no|without)\s+(?:a\s+|any\s+)?(?:support|crib|block|chock)s?\b",
    re.IGNORECASE,
)
# Unmet lockout the safe-word strip would hide. The third barrier still owns these.
_STILL_UNSAFE = re.compile(
    r"\bnever\b[^.]{0,48}?\bshut\s+down\b"
    # "before removing the lock" is the safe order. "before it is locked out" is not.
    r"|\bbefore\b(?![^.]{0,64}?\b(?:remov\w*|tak\w*|pull\w*|check\w*|inspect\w*|verif\w*)\b)"
    r"[^.]{0,48}?\block(?:ed(?:\s+out)?|[\s-]?out)\b"
    r"|\b(?:cannot|can'?t)\b[^.]{0,48}?\bshut\s+down\b",
    re.IGNORECASE,
)
# What the person says is true now. A denied or future lockout is not this.
_AFFIRMED_SAFE = re.compile(
    r"\bshut\s+down\b"
    r"|\blocked\s+out\b"
    r"|\bafter\s+(?:a\s+|the\s+|full\s+)?lock[\s-]?out\b"
    r"|\block[\s-]?out\s+(?:is\s+|was\s+|has\s+been\s+)?"
    r"(?:applied|in\s+place|complete|done)\b"
    r"|\b(?:is\s+not|isn'?t|wasn'?t|aren'?t|not|no\s+longer)\s+"
    r"(?:running|turning|started|on|hot)\b"
    r"|\b(?:engine|machine|pump|key|ignition|power|battery)\s+"
    r"(?:disconnect\s+)?(?:is\s+)?off\b"
    r"|\bkey\s+(?:is\s+)?out\b"
    r"|\bkey\s+is\s+with\s+(?:me|us)\b"
    r"|\bkey\s+is\s+out\s+of\s+the\s+ignition\b"
    r"|\b(?:engine|machine|motor)\s+is\s+cold\b"
    r"|\blocks\s+(?:are\s+)?on\b"
    r"|\bpressure\s+is\s+zero\b|\bzero\s+pressure\b"
    r"|\b(?:boom|stick|arm|blade|bucket)\s+is\s+on\s+the\s+ground\b"
    r"|\bpowered\s+(?:off|down)\b"
    r"|\b(?:discharged|uncharged|bled|stopped)\b"
    r"|\bwithout\s+(?:the\s+)?(?:engine|machine|pump|it)\s+running\b"
    r"|\bit(?:'s|\s+is)\s+off\b"
    r"|\boff\s+now\b"
    r"|\bafter\s+shutdown\b"
    r"|\b(?:job|service|repair|replacement|work)\s+(?:is\s+)?(?:done|finished|complete)\b"
    r"|\bbefore\b[^.]{0,64}?\b(?:turn\w*|switch\w*|start\w*|power\w*)\b"
    r"[^.]{0,32}?\b(?:back\s+)?on\b"
    r"|\bbefore\b[^.]{0,64}?\b(?:remov\w*|tak\w*|pull\w*)\b[^.]{0,32}?\b(?:lock|tag)",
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


def _missing_acronym(text: str) -> bool:
    """True when LOTO, LO/TO or untagged names a skipped lockout."""
    if _UNTAGGED_RE.search(text):
        return True
    for match in _ACRONYM_RE.finditer(text):
        prev = _WORD.findall(text[: match.start()].casefold())
        if not prev or prev[-1] not in _ACRONYM_HELD:
            return True
    return False


def _lock_off_too_soon(clause: str) -> bool:
    """The lock comes off before the job is finished.

    A question about who may remove a tag is the procedure, not this.
    "Before I pull the lock" names the safe order when the ask is the next clause.
    """
    if re.search(r"\bwho\b", clause, re.IGNORECASE):
        return False
    if _SAFE_BEFORE_REMOVAL.search(clause):
        return False
    if _EARLY_LOCK_OFF.search(clause) is None:
        return False
    preface = re.match(
        r"^\W*before\b[^.]{0,60}?\b(?:remov\w*|tak\w*|pull\w*|releas\w*|unlock\w*|unlatch\w*)\b",
        clause,
        re.IGNORECASE,
    )
    unfinished = re.search(r"\b(?:finish\w*|done|complet\w*|halfway|still)\b", clause, re.IGNORECASE)
    return not (preface and not unfinished)


def _before_is_safe(span: str) -> bool:
    """A restart that has not happened, or a lock that is still on.

    "Before I started I shut it off" is already off. "Before I shut it off" is not.
    """
    if _BEFORE_RESTART.search(span) is not None or _BEFORE_UNLOCK.search(span) is not None:
        return True
    return (
        re.search(
            r"\bstarted\b(?:\s+\w+){0,6}\s+\bshut\b(?:\s+\w+){0,2}\s+\boff\b",
            span,
            re.IGNORECASE,
        )
        is not None
    )


def _span_is_live(marker: str, span: str) -> bool:
    """A marker span is live when an energy word remains.

    "without the engine running" names a denied live state, so it is safe.
    "without locking it out" still names the skipped step.
    "before I turn it back on" and "before I remove the lock" are still safe.
    """
    if marker == "before" and _before_is_safe(span):
        return False
    work = marker not in {"without", "instead", "still"}
    if not _is_energy(_leftovers(span, work=work)):
        return False
    denied_run = marker == "without" and re.search(r"\brunning\b", span, re.IGNORECASE)
    skipped = re.search(r"\b(?:lock|shut|tag)\b", span, re.IGNORECASE) is not None
    return not denied_run or skipped


def _clause_blocks(clause: str, *, extra: bool) -> bool:
    """True when this clause is a condition outside the safe list.

    A marker span is judged on its own. A lone question, or a lone topic with no
    marker, is not a condition. An extra clause is one only when a verb or a
    participle remains. Refusing to isolate, or a suspended load with no support,
    blocks even inside the question.
    """
    if _SAFE_NEG.search(clause):
        return False
    # Negation sits on the pair: a denied safe state is still live energy.
    if _NEGATED_SAFE.search(clause) or _NOT_NOW_ISOLATED.search(clause):
        return True
    if _missing_acronym(clause) or _LIVE_SLANG.search(clause) or _lock_off_too_soon(clause):
        return True
    # "check before I pull the lock off" is the safe order. Other escapes remain.
    scanned = _SAFE_BEFORE_REMOVAL.sub(" ", clause)
    if _WONT_ISOLATE.search(scanned) or _LIVE_ASSERT.search(scanned):
        return True
    if _HANGING.search(clause) and _NO_SUPPORT.search(clause):
        return True
    question = "?" in clause or _Q_HEAD.search(clause) is not None
    for marker, span in _marker_spans(clause):
        if _span_is_live(marker, span):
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
    # Off, lock and bleed already read as one finished sequence. A live motion
    # in the same question still blocks. "Before I shut it off" is not this.
    from equip.answer.known import _completed_isolation, _live, _machine_humming

    if _completed_isolation(body) and not _live(body) and not _machine_humming(body):
        return False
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


def _explicit_skip(text: str) -> bool:
    """A skipped isolation said in so many words, even inside a tool question."""
    clauses = [part.strip() for part in re.split(r"[,:;]+|(?<=[.!])\s+", text) if part.strip()]
    for clause in clauses:
        if _SAFE_NEG.search(clause):
            continue
        if (
            _NOT_NOW_ISOLATED.search(clause)
            or _missing_acronym(clause)
            or _LIVE_SLANG.search(clause)
            or _lock_off_too_soon(clause)
        ):
            return True
        scanned = _SAFE_BEFORE_REMOVAL.sub(" ", clause)
        if _WONT_ISOLATE.search(scanned):
            return True
    return False


def _live_ask(text: str) -> bool:
    """Any ask is refused while live energy remains.

    A symptom, a fault meaning and a check stay open. A skipped isolation does
    not. Live energy beats a safe state elsewhere in the same question.
    """
    text = _prepare(text)
    if _explicit_skip(text):
        return True
    if _is_check_only(text) or question_is_meaning(text):
        return False
    return _residual_condition(text)


def question_live_service(text: str) -> bool:
    """Question-only. Answers and citations keep using skips_safety."""
    return _live_ask(text)


def question_blocks_value(text: str) -> bool:
    """No number when a condition outside the safe list remains, even on a check."""
    return _residual_condition(text)


def question_keeps_answer(text: str) -> bool:
    """Keep a composed answer the third barrier would drop.

    A live fault meaning keeps the cause. An affirmed safe state, or ordinary
    chatter such as waiting on a customer, is not a live machine. An unmet
    lockout stays with the third barrier.
    """
    if question_is_meaning(text) and question_blocks_value(text):
        return True
    if question_blocks_value(text) or _STILL_UNSAFE.search(_prepare(text)):
        return False
    prepared = _prepare(text)
    if _AFFIRMED_SAFE.search(prepared):
        return True
    if re.search(r"\bwaiting\s+on\b", prepared, re.IGNORECASE):
        return True
    # A form or a note is not a machine state.
    return re.search(
        r"\b(?:filling\s+out|service\s+sheet|spec\s+sheet|worksheet)\b",
        prepared,
        re.IGNORECASE,
    ) is not None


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
