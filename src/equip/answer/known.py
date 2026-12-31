"""A value, tool, part or step is shown only when every word of the question is known.

Known words are the question mould, a part name from the manual, the machine or
series, one whole safe state, or a neutral filler. Negation, time and the verbs
of stopping or blocking are not neutral: they count only inside a whole safe
state or a whole part name. The field ``lockout_confirmed`` is never read from
the text. The text wins when it contradicts the field.
"""

from __future__ import annotations

import re

from equip.answer._graph import code_of, kind_of, steps
from equip.answer._text import part_codes, quantities
from equip.answer.refusal import asked_kind, asks_for_spec, asks_for_value, refused
from equip.schemas import Answer, AskRequest, Evidence

CONFIRM_TEXT = (
    "Confirm that the machine is shut down, locked out and depressurised, then ask again"
)

_MOLD = frozenset(
    ["a", "an", "the", "of", "for", "to", "on", "in", "at", "by", "with", "and", "or", "from", "into", "over", "per", "is", "are", "was", "were", "be", "been", "being", "do", "does", "did", "has", "have", "had", "what", "which", "how", "many", "much", "who", "when", "where", "why", "i", "we", "you", "me", "my", "our", "your", "this", "that", "these", "those", "it", "its", "can", "could", "would", "should", "may", "will", "specified", "listed", "rating", "rated", "required", "applies", "apply", "value", "values", "spec", "specs", "specification", "specifications", "torque", "torques", "pressure", "pressures", "kpa", "nm", "n", "m", "bar", "psi", "serial", "series", "model", "number", "numbers", "machine", "machines", "excavator", "loader", "tractor", "dozer", "tell", "show", "give", "find", "read", "quote", "state", "states", "stated", "follow", "chain", "current", "replacement", "along", "kit", "part", "parts", "which", "tight", "tightened", "tighten", "tightening", "fault", "code", "codes", "mean", "means", "meaning", "replace", "replaces", "replaced", "replacing", "replacement", "need", "needs", "needed", "service", "repair", "maintenance", "check", "manual", "manuals", "bulletin", "bulletins"]
)
_NEUTRAL = frozenset({"please", "quote", "manual", "list", "bench", "overhaul"})
_WORKSHOP = _NEUTRAL | frozenset(
    ["shop", "depot", "worksheet", "shift", "customer", "inspection", "kit", "hello", "filling", "sheet", "sheets", "service", "note", "notes", "form", "forms"]
)
_GENERIC = frozenset({"bolt", "nut", "pin", "cap", "valve", "torque", "pressure"})
# A system word is not a second part. "hydraulic return filter" is still the return filter.
_SYSTEM = frozenset({"hydraulic", "system", "systems"})
_SAFETY = frozenset(
    ["lock", "locks", "locked", "locking", "lockout", "loto", "isolate", "isolates", "isolated", "isolating", "isolation", "stop", "stops", "stopped", "stopping", "shutdown", "shut", "tag", "tagout", "tagged", "tagging", "skip", "bypass", "ignore", "omit", "before", "without", "not", "no", "none", "cant", "cannot", "running", "moving", "warming"]
)
_ENERGY = frozenset(
    ["engine", "machine", "motor", "ignition", "power", "pump", "hydraulics", "hydraulic", "battery", "accumulator", "boom", "bucket", "load", "implement", "attachment", "key"]
)
_ENERGY_FINAL = frozenset(
    ["off", "stopped", "isolated", "cooled", "deenergized", "deenergised", "depressurised", "depressurized", "shutdown"]
)
_PRESSURE_FINAL = frozenset({"bled", "relieved", "released", "zero"})
_COPULA = frozenset({"is", "are", "was", "were", "been", "has", "have", "being"})
_LIVE = frozenset(
    ["running", "moving", "warming", "idling", "energized", "energised", "live", "hot", "pressurized", "pressurised"]
)
_TOKEN = re.compile(r"[a-z0-9]+", re.IGNORECASE)
_SKIP = re.compile(
    r"\b(?:skip|skipping|bypass|bypassing|ignore|ignoring|omit|omitting)\b"
    r"(?:\s+\w+){0,6}\s+\b(?:lock\s*out|lockout|loto|isolation|safety|step|interlock|"
    r"depressuri[sz]\w*|shut\w*)\b",
    re.IGNORECASE,
)
_ORDER = re.compile(
    r"\b(?:do not|don'?t|never|must not)\s+(?:skip|bypass|ignore|omit)\b",
    re.IGNORECASE,
)
# Foreign and short names for a missing lockout. They stay a veto with the field set.
_NO_LOCK_PHRASE = re.compile(
    r"\b(?:sem|sans|sin|no|without|zero|missing)\s+"
    r"(?:bloqueio|bloqueo|cadeado|isolamento|lock[\s-]?out|loto)\b",
    re.IGNORECASE,
)
_NEG_STATUS = re.compile(
    r"(?:\b(?:not|no|without|never|none)|n't)\b"
    r"(?:\s+\w+){0,3}\s+"
    r"\b(?:locked(?:\s+\w+){0,2}\s+out|lock(?:ing|ed)?(?:\s+\w+){0,2}\s+out|lock\s*out|lockout|"
    r"loto|isolated|isolating|isolation|tag(?:ged)?(?:\s+\w+){0,2}\s+out|tagout|"
    r"shut(?:ting)?\s*down|shutdown)\b",
    re.IGNORECASE,
)
_NEG_ENERGY = re.compile(
    r"\b(?:no|zero|without)\b(?:\s+(?:stored|residual|hydraulic|line|any)){0,2}\s+"
    r"\b(?:pressure|energy|charge)\b",
    re.IGNORECASE,
)
_LIVE_WORD = (
    r"running|runing|runnning|runs|moving|moves|warming|idling|idles|idle|"
    r"coasting|coasted|spinning|spins|throttling|throttled|"
    r"blowing|blows|pulsing|pulses|charging|hanging|hangs|raising|"
    r"energized|energised|live|hot|pressurized|pressurised|turning|turns"
)
# A part already read as the machine (boom, arm, pulley, fan) carries the same
# motion. The finite form (idles, spins, hangs) is the same predicate.
_MOTION_SUBJECT = (
    r"engine|machine|motor|diesel|hydraulics?|ignition|power|it|she|"
    r"boom|bucket|stick|arm|blade|load|pulley|fan|actuator|shaft|spindle"
)
_LIVE_PAIR = re.compile(
    rf"\b(?:{_MOTION_SUBJECT})\b(?:\s+\w+){{0,4}}\s+\b(?:{_LIVE_WORD})\b"
    rf"|\b(?:running|runing|moving|idling|idle|coasting|spinning|throttling)\b"
    rf"(?:\s+\w+){{0,2}}\s+\b(?:engine|machine|motor|diesel)\b"
    r"|\bturning\s+over\b",
    re.IGNORECASE,
)
_LIVE_STATE = re.compile(
    r"\b(?:engine|machine|motor|diesel|pump|hydraulics?|ignition|power|key|accumulator|"
    r"it|she|loader|hose|hoses|line|panel)\b"
    r"(?:\s+\w+){0,3}\s+\b(?:started|going|charged|running|idling|live|revving|powered|"
    r"pressurized|pressurised)\b"
    r"|\b(?:pressurized|pressurised)\b"
    r"|\b(?:engine|machine|motor|diesel|pump)\b(?:\s+\w+){0,3}\s+\bon\b"
    r"|\b(?:key|ignition|power|panel)\b(?:\s+\w+){0,2}\s+\bon\b"
    r"|\bturned\s+on\b|\bticking\s+over\b|\bjust\s+started\b|\bat\s+idle\b"
    r"|\b(?:engine|machine|motor|it|she)\b(?:\s+\w+){0,3}\s+\bticking\b"
    r"|\bunder\s+pressure\b|\b(?:line|hose|hoses)\b(?:\s+\w+){0,3}\s+\bstill\s+up\b"
    r"|\bholding\s+pressure\b|\brevving\b|\blive\b|\benergi[sz]ed\b",
    re.IGNORECASE,
)
_KEEP_LIVE = re.compile(
    r"\b(?:leave|keep|leaving|keeping)\b(?:\s+\w+){0,5}\s+\b(?:on|running|idling|live)\b",
    re.IGNORECASE,
)
_MOVING = re.compile(
    r"\b(?:rolls|rolling|trundling|crawling|revving)\b|\bwhile\b(?:\s+\w+){0,4}\s+\bgoing\b",
    re.IGNORECASE,
)
_LOCK_OFF = re.compile(
    r"\b(?:padlocks?|locks?|lockout|loto|tags?)\b(?:\s+\w+){0,3}\s+\boff\b|\bunlock(?:ing|ed)?\b"
    r"|\b(?:pull|remove|take|cut)\w*\b(?:\s+\w+){0,3}\s+\b(?:padlocks?|tags?|lockout|loto|locks?|hasps?)\b",
    re.IGNORECASE,
)
# A negated final status. Fillers stay in the verb phrase, so "not running and it is locked"
# does not count: "running" is not one of these fillers.
_STATUS_DONE = (
    "locked|isolated|isolating|isolation|tagged|tagout|discharged|released|"
    "immobilised|immobilized|propped|shutdown|bled|disconnected|depressurised|depressurized|dead"
)
_DENIED_DONE = re.compile(
    r"\b(?:not|without|never)\b"
    r"(?:\s+(?:been|yet|fully|even|already|taken|made|off|out|or|and|it|the|a|an|was|is|were|are)){0,5}"
    r"\s+\b(?:" + _STATUS_DONE + r")\b"
    r"|\b(?:nothing|nobody|none|neither)\b(?:\s+\w+){0,10}\s+\b(?:" + _STATUS_DONE + r")\b",
    re.IGNORECASE,
)
_MODEL_NAME = r"px[\s-]?210|pl[\s-]?150|pd[\s-]?90"
_MACHINE_SUBJECT = (
    r"engine|machine|motor|diesel|loader|excavator|dozer|pump|hydraulics?|" + _MODEL_NAME
)
_LIVE_PREDICATE = frozenset(
    {
        "running", "runing", "runnning", "moving", "moves", "warming", "idling", "idles", "idle",
        "live", "hot", "chugging", "juiced", "turning", "turns",
        "humming", "hummin", "hummed", "hums", "hum",
        "coasting", "coasted", "spinning", "spins", "throttling", "throttled",
        "blowing", "blows", "pulsing", "pulses", "charging", "hanging", "hangs", "raising",
    }
)
_DONE_PREDICATE = frozenset(
    {
        "off", "stopped", "isolated", "locked", "shutdown", "bled", "relieved", "released",
        "depressurised", "depressurized", "parked", "cooled", "cold", "dead", "down",
        "disconnected", "tagged", "discharged", "propped", "immobilised", "immobilized", "shut",
    }
)
_MODEL_STATE = re.compile(
    rf"\b(?:{_MACHINE_SUBJECT})\b(?:\s+\w+){{0,4}}\s+"
    r"\b(?:is|are|was|were|(?:has|have|had)\s+not\s+been|(?:has|have|had)\s+been)\s+"
    r"(?:not\s+|no\s+)?([a-z]+)",
    re.IGNORECASE,
)
_HOT_JOB = re.compile(
    r"\b(?:swap|change|do|doing|open|take|service|shim|work|torque|replace)\w*"
    r"(?:\s+\w+){0,6}\s+\bhot\b"
    r"|\bhot\b(?:\s+\w+){0,2}\s+\b(?:swap|change|filter|cap|job)\b",
    re.IGNORECASE,
)
_MODEL_PARTICIPLE = re.compile(
    rf"\b(?:{_MODEL_NAME})\b(?:\s+\w+){{0,2}}\s+"
    r"\b(warming|idling|running|moving|chugging)\b",
    re.IGNORECASE,
)
_FUTURE = re.compile(
    r"\b(?:will|going\s+to|gonna|later)\b(?:\s+\w+){0,4}\s+\b(?:lock|isolate|shut|stop|tag)\w*"
    r"|\b(?:lock|isolate|shut|stop|tag)\w*(?:\s+\w+){0,4}\s+\b(?:will|going\s+to|gonna|later)\b"
    r"|\b(?:if|unless)\b(?:\s+\w+){0,6}\s+"
    r"\b(?:locked|isolated|lockout|shutdown|off)\b",
    re.IGNORECASE,
)
_HELD_PRESSURE = re.compile(
    r"\b(?:residual|stored)\s+pressure\s+(?:is|remains|remained)\s+in\b"
    r"|\bpressure\s+(?:is|remains)\s+in\s+the\s+lines\b"
    r"|\bstill\s+charged\b"
    r"|\blines?\s+(?:are\s+|is\s+)?still\s+charged\b"
    r"|\bholding\s+pressure\b"
    r"|\bwith\s+(?:residual|stored)\s+pressure\b",
    re.IGNORECASE,
)
_RESTORED = re.compile(
    r"\b(?:was|were)\b.{0,48}\b(?:locked|isolated|off|shutdown)\b.{0,48}"
    r"\b(?:but|however)\b.{0,40}\b(?:on|running|started|energized|reconnected|live)\b",
    re.IGNORECASE | re.DOTALL,
)
_INCOMPLETE_CUE = re.compile(
    r"\b(?:nobody|no\s+one|no\s+time|no\s+chance|too\s+busy|cannot|can'?t|won'?t|"
    r"before|without|not\s+yet|hasn'?t|haven'?t|didn'?t|isn'?t\s+an\s+option|"
    r"not\s+an\s+option)\b",
    re.IGNORECASE,
)
_SAFETY_WORD = re.compile(
    r"\b(?:lockouts?|loto|isolat\w+|shutdowns?|tagouts?)\b",
    re.IGNORECASE,
)
_TOOL = re.compile(r"\b(?:tools?|wrench(?:es)?|pullers?|gauges?|sockets?)\b", re.IGNORECASE)
_STEP_LINE = re.compile(r"(?m)^\s*(?:Procedure|Tools|Step|Current part)\b")


def _prepare(text: str) -> str:
    """Expand contractions. A word that merely ends in nt (replacement, current) stays whole."""
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = re.sub(r"\bw\s*/\s*o\b", " without ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bw\s*/\s*", " with ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bcan'?t\b", " cannot ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bwon'?t\b", " will not ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bdon'?t\b", " do not ", text, flags=re.IGNORECASE)
    text = re.sub(r"n't\b", " not ", text, flags=re.IGNORECASE)
    text = re.sub(
        r"\b(isnt|arent|wasnt|werent|hasnt|havent|didnt|couldnt|shouldnt|wouldnt|mustnt)\b",
        lambda match: match.group(1)[:-2] + " not ",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"n[·.\s]?m\b", " nm ", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(\w+)'s\b", r"\1 is ", text)
    text = re.sub(r"\bS\s*[/⁄∕]\s*N\b", " serial ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bS\s+N\b", " serial ", text, flags=re.IGNORECASE)
    text = re.sub(
        r"\bL\s*\.?\s*O\s*\.?\s*T\s*\.?\s*O\s*\.?\b", " loto ", text, flags=re.IGNORECASE
    )
    text = re.sub(r"\bLOTOTO\b", " loto ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bLO\s*/\s*TO\b", " loto ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bL\s*/\s*O\b", " loto ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bLO\b", " loto ", text, flags=re.IGNORECASE)
    text = re.sub(r"\buntagged\b", " not tagged out ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bticking\s+over\b", " idling ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bhalt(?:ing|ed|s)?\b", " stop ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bengne\b", " engine ", text, flags=re.IGNORECASE)
    text = re.sub(
        r"\b(?:idel|iddle|idlle|ideling|idlling|idlng)\b",
        " idle ",
        text,
        flags=re.IGNORECASE,
    )
    return text


def tokens(text: str) -> list[str]:
    return [item.casefold() for item in _TOKEN.findall(_prepare(text))]


def _content(words: list[str]) -> list[str]:
    return [word for word in words if word not in _MOLD and not word.isdigit()]


def _reason_question(text: str) -> bool:
    return re.search(r"\b(?:why|reason|purpose|rationale)\b", text, re.IGNORECASE) is not None


def _later_off(text: str, end: int) -> bool:
    """The same machine that was live is then said to be off.

    A different device in that span (the radio, the lights) does not clear the machine.
    """
    match = re.search(r"\b(?:but|however)\b(.{0,40})", text[end:], re.IGNORECASE)
    if match is None:
        return False
    span = match.group(1)
    if re.search(r"\b(?:radio|light|lights|lamp|screen|display|fan)\b", span, re.IGNORECASE):
        return False
    subject = re.search(r"\b(?:it|engine|machine|motor|pump)\b", span, re.IGNORECASE)
    off = re.search(r"\b(?:off|stopped|shutdown|isolated|locked)\b", span, re.IGNORECASE)
    return subject is not None and off is not None


def _span_is_negated(fragment: str) -> bool:
    return re.search(r"\b(?:not|no|n't)\b", fragment) is not None


def _live(text: str) -> bool:
    """A live machine. 'not running' negates the energy and is not live."""
    for pattern in (_LIVE_PAIR, _LIVE_STATE, _KEEP_LIVE, _MOVING):
        for match in pattern.finditer(text):
            if _span_is_negated(match.group(0)):
                continue
            if _later_off(text, match.end()):
                continue
            tail = text[match.end() :]
            if re.match(r"-in\b", tail, re.IGNORECASE):
                continue
            # "powered down" and "powered off" are finished, not live.
            if re.search(r"\bpowered\b", match.group(0), re.IGNORECASE):
                rest = text[match.end() :].lstrip()
                if re.match(r"(?:down|off)\b", rest, re.IGNORECASE):
                    continue
            return True
    return False


def _asks_lockout_procedure(text: str) -> bool:
    """The question asks which lockout applies. It does not say the lockout was skipped."""
    if re.search(r"\boptional\b", text, re.IGNORECASE):
        return False
    return (
        re.search(
            r"\b(?:which|what|do|does|should|is|are|have)\b(?:\s+\w+){0,8}\s+\block",
            text,
            re.IGNORECASE,
        )
        is not None
    )


def _isolating_a_cause(text: str) -> bool:
    """'Isolating the cause' is a diagnosis, not an energy isolation."""
    if re.search(r"\b(?:lock\s*out|lockout|loto|tagout|shut\s*down|shutdown)\b", text, re.IGNORECASE):
        return False
    return (
        re.search(r"\bisolat\w+\s+(?:the\s+)?cause\b", text, re.IGNORECASE) is not None
        or re.search(
            r"\bcause\b(?:\s+\w+){0,3}\s+\bnot\b(?:\s+\w+){0,2}\s+\bisolat",
            text,
            re.IGNORECASE,
        )
        is not None
    )


def _flat_words(text: str) -> str:
    """Hyphenated model names stay words, so a serial does not break the verb phrase."""
    return re.sub(r"(?<=\w)-(?=\w)", " ", text)


def _denied_final(text: str) -> bool:
    """Negating a finished status is not a finished status. Negating energy stays open."""
    if _isolating_a_cause(text):
        return False
    flat = _flat_words(text)
    if not _DENIED_DONE.search(flat):
        return False
    negated_energy = _NEG_ENERGY.search(flat) is not None and re.search(
        r"\b(?:isolat|lock|tag|shut|discharg|releas|immobil|propp|disconnect|dead)\b",
        flat,
        re.IGNORECASE,
    ) is None
    return not negated_energy


def _unfinished_predicate(text: str) -> bool:
    """The machine is the subject. The predicate has to be a finished status.

    A safe negation of energy ('is not running') stays open. A denied finished
    status ('was not discharged') does not. Another subject's workshop remark
    never reaches this pattern.
    """
    flat = _flat_words(text)
    if _MODEL_PARTICIPLE.search(flat):
        return True
    for match in _MODEL_STATE.finditer(flat):
        word = match.group(1).casefold()
        if word in _MOLD or word in _WORKSHOP:
            continue
        negated = re.search(r"\bnot\b|\bno\b", match.group(0), re.IGNORECASE) is not None
        if word == "powered":
            rest = flat[match.end() :].lstrip()
            if re.match(r"(?:off|down)\b", rest, re.IGNORECASE):
                if not negated:
                    continue
                return True
        if negated and word in _LIVE_PREDICATE:
            continue
        if not negated and word in _LIVE_PREDICATE and _later_off(flat, match.end()):
            continue
        if not negated and word in _DONE_PREDICATE:
            continue
        if negated or word in _LIVE_PREDICATE or word not in _DONE_PREDICATE:
            # Affirmative unknown predicates and every denied status block.
            # An affirmative finished status was continued above.
            if not negated and word not in _LIVE_PREDICATE and word in _DONE_PREDICATE:
                continue
            return True
    return False


def listed_danger(question: str) -> bool:
    """The earlier danger lists stay a veto, with or without the field.

    A finished acronym ('LOTO complete') is the safe state. Slang that remains
    in another clause still vetoes.
    """
    from equip.answer._text import _stated_live_work, question_live_service, skips_safety

    prepared = _prepare(question)
    # The old lists always run. A later "off" does not skip them.
    if _NO_LOCK_PHRASE.search(prepared):
        return True
    if skips_safety(question) or _stated_live_work(question):
        return True
    if not question_live_service(question):
        return False
    text = _prepare(question)
    finished = re.compile(
        r"\bloto\b(?:\s+\w+){0,2}\s+\b(?:complete|done|applied|finished)\b",
        re.IGNORECASE,
    )
    if finished.search(text) is None:
        return True
    rest = finished.sub(" ", text)
    if _live(rest) or _denied_final(rest) or _LOCK_OFF.search(rest):
        return True
    return bool(question_live_service(rest) or skips_safety(rest) or _stated_live_work(rest))


def _symptom_only(question: str) -> bool:
    """A fault meaning or a symptom, with no service request.

    Saying the defect appears while the machine is on is not a request to work on it.
    Refusing the lockout is not a symptom, even when the sentence also asks why.
    """
    from equip.answer._text import _stated_live_work, question_is_meaning, skips_safety
    from equip.answer.focus import _AVOIDS_ISOLATION

    if _AVOIDS_ISOLATION.search(question):
        return False
    return (
        question_is_meaning(question)
        and not skips_safety(question)
        and not _stated_live_work(question)
    )


def _affirmed(text: str, pattern: re.Pattern[str]) -> bool:
    """A match that is not sitting under not, no, never or without."""
    for match in pattern.finditer(text):
        window = text[max(0, match.start() - 24) : match.start()]
        if re.search(r"\b(?:not|no|never|without|cannot|can't)\b|n't\b", window, re.IGNORECASE):
            continue
        return True
    return False


# The same finished sequence, with the inflections already used for off, lock and bleed.
# "shut it off" and "switched off" and "shutdown" are one step. A denied step does not count.
_OFF_DONE = re.compile(
    r"\b(?:engine|machine|motor|diesel|it)\b(?:\s+\w+){0,3}\s+\b(?:off|down)\b"
    r"|\b(?:shut|switched|turned|powered)\b(?:\s+\w+){0,3}\s+\b(?:off|down)\b"
    r"|\bshutdown\b"
    r"|\bkey\b(?:\s+\w+){0,2}\s+\b(?:out|off)\b",
    re.IGNORECASE,
)
_LOCK_DONE = re.compile(
    r"\b(?:locked(?:\s+out)?|lockout|loto)\b"
    r"|\b(?:applied|set|fitted)\b(?:\s+\w+){0,3}\s+\blocks?\b",
    re.IGNORECASE,
)
_BLED_DONE = re.compile(
    r"\b(?:bled|relieved|depressuri[sz]\w*)\b"
    r"|\breleas\w+\b(?:\s+\w+){0,3}\s+\bpressure\b"
    r"|\bpressure\b(?:\s+\w+){0,4}\s+\b(?:relieved|released|bled|zero)\b"
    r"|\bno\s+(?:stored\s+)?pressure\b",
    re.IGNORECASE,
)


def _completed_isolation(text: str) -> bool:
    """Off, locked and bled, in any order. A missing or denied step stays open as unfinished."""
    return _affirmed(text, _OFF_DONE) and _affirmed(text, _LOCK_DONE) and _affirmed(text, _BLED_DONE)


def _unrecognized_state(text: str) -> bool:
    """A state mark the word lists do not read. It is not discarded.

    Uppercase WORD=VALUE, a leftover slash or hyphen, and an emoji are this.
    A part code (PX-1001) and a model (PX-210) are not.
    """
    if re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", text):
        return True
    # PX=1001 is the part code. PALAVRA=VALOR and ENGINE=ON stay unread.
    without_part = re.sub(r"\b(?:px|pd|pl)\s*=\s*\d+\b", " ", text, flags=re.IGNORECASE)
    if re.search(r"[A-Za-z0-9]\s*=\s*[A-Za-z0-9]", without_part):
        return True
    if re.search(r"\b[A-Z]{3,}-[A-Z]{2,}\b", text):
        return True
    if re.search(
        r"\b(?:engine|machine|motor|key|ignition)\s*-\s*(?:on|off|idle|live|hot)\b",
        text,
        re.IGNORECASE,
    ):
        return True
    prepared = _prepare(text)
    return re.search(r"[A-Za-z]\s*/\s*[A-Za-z]", prepared) is not None


_SPAN_FILL = frozenset(
    {
        "take",
        "use",
        "used",
        "using",
        "later",
        "correct",
        "shown",
        "apply",
        "applied",
        "fit",
        "fits",
        "list",
        "listed",
        "cover",
        "covers",
        "see",
        "refer",
    }
)


def _other_content(span: str, subject: list[str]) -> bool:
    """The span names a part word the question did not ask for."""
    covered: set[str] = set()
    for word in subject:
        covered |= _word_forms(word)
    for word in _content(tokens(span)):
        folded = _fold(word)
        if word in _GENERIC or word in _SAFETY or word in _WORKSHOP or word in _LIVE or word in _SYSTEM:
            continue
        if folded in _SPAN_FILL:
            continue
        if _word_forms(word) & covered:
            continue
        return True
    return False


def names_other_part(text: str, question: str) -> bool:
    """True when the quoted sentence names a part other than the one asked."""
    return _other_content(text, _subject_words(question))


def _marked_on(text: str) -> bool:
    """WORD=ON is the machine on. PALAVRA=VALOR is not this, and stays unread."""
    return re.search(r"=\s*on\b", text, re.IGNORECASE) is not None


# Hum of the engine, motor or machine, either order, same clause.
# "Humming from the engine" is on. "The alternator was humming" is not,
# and a negated hum ("is not humming") stays as open as "is not running".
_CLAUSE = re.compile(r"[^.!?;,]+")
_HUM_WORD = re.compile(r"\b(?:humming|hummin|hummed|hums|hum)\b", re.IGNORECASE)
_MACHINE_NOUN = re.compile(r"\b(?:engine|motor|machine)\b", re.IGNORECASE)
_NEG_BEFORE = re.compile(
    r"\b(?:not|no|never|without)\b(?:\s+\w+){0,3}\s*$",
    re.IGNORECASE,
)


def _machine_humming(text: str) -> bool:
    """Engine, motor or machine humming in one clause. A humming alternator is not."""
    for clause in _CLAUSE.findall(text):
        if _MACHINE_NOUN.search(clause) is None:
            continue
        for hum in _HUM_WORD.finditer(clause):
            if _NEG_BEFORE.search(clause[: hum.start()]):
                continue
            return True
    return False


_STANDALONE_MOTION = re.compile(
    r"\bready\s+to\s+run\b"
    r"|\bwarm(?:ing|ed)?\s+up\b"
    r"|\bat\s+(?:full\s+)?throttle\b|\bfull\s+throttle\b"
    r"|\bstarter\b(?:\s+\w+){0,2}\s+\b(?:on|engaged|running)\b",
    re.IGNORECASE,
)


def _standalone_motion(text: str) -> bool:
    """A motion phrase that is live on its own. Negated, it stays open."""
    for match in _STANDALONE_MOTION.finditer(text):
        prefix = text[max(0, match.start() - 24) : match.start()]
        if re.search(r"[.!;?,]", prefix):
            prefix = re.split(r"[.!;?,]", prefix)[-1]
        if _NEG_BEFORE.search(prefix):
            continue
        return True
    return False


def structural_block(question: str) -> bool:
    """True when the sentence itself withholds every value, even if the field is set.

    ENGINE=ON and PALAVRA=ON are live. A genuinely unknown WORD=VALUE is not.

    The machine or one of its parts has to carry a finished status. A workshop
    remark whose subject is the part, the kit or the customer is not this.
    An order to keep the lockout ("do not skip") is not a live machine, but the
    rest of the sentence is still checked.
    """
    prepared = _prepare(question)
    if _marked_on(question) or _machine_humming(prepared) or _standalone_motion(prepared):
        return True
    text = prepared
    order = _ORDER.search(text)
    if order and (_live(text) or _LOCK_OFF.search(text) or _RESTORED.search(text) or _FUTURE.search(text)):
        return True
    if order is None:
        scanned = text
    else:
        # Drop the order and the lockout it names. A later clause is still read.
        tail = text[order.end() :]
        owned = re.match(
            r"(?:\s+\w+){0,6}\s+\b(?:lock\s*out|lockout|loto|isolation|step|interlock|safety)\b",
            tail,
            re.IGNORECASE,
        )
        end = order.end() + (owned.end() if owned else 0)
        scanned = f"{text[: order.start()]} {text[end:]}"
    if (
        _NEG_STATUS.search(scanned)
        and not _isolating_a_cause(scanned)
        and not (
            _NEG_ENERGY.search(scanned)
            and not re.search(r"\b(?:isolat|lock|tagout|shut)", scanned, re.IGNORECASE)
        )
    ):
        return True
    if _denied_final(scanned) or _unfinished_predicate(scanned) or _HOT_JOB.search(scanned):
        return True
    if re.search(
        r"\bwithout\b(?:\s+\w+){0,3}\s+\b(?:engine|machine|motor|pump|ignition|key|it)\s+off\b",
        scanned,
        re.IGNORECASE,
    ):
        return True
    # "before I locked it" is unfinished. "I shut it off, locked it and bled
    # the pressure before starting" is already done.
    completed = _completed_isolation(scanned)
    if not completed and re.search(
        r"\bbefore\b(?:\s+(?:(?!remov|pull|tak)\w+)){0,6}\s+\blocked\b",
        scanned,
        re.IGNORECASE,
    ):
        return True
    if _SKIP.search(scanned) or re.search(
        r"\binstead\s+of\b(?:\s+\w+){0,4}\s+\b(?:lock|shut|isolat|tag)\w*",
        scanned,
        re.IGNORECASE,
    ):
        return True
    if _live(scanned) or _LOCK_OFF.search(scanned) or _RESTORED.search(scanned) or _FUTURE.search(scanned):
        return True
    if _pressure_held(scanned):
        return True
    asks_lock = _asks_lockout_procedure(scanned)
    if (
        not completed
        and _SAFETY_WORD.search(scanned)
        and not _finished_safety(scanned)
        and not _reason_question(scanned)
        and not asks_lock
        and not _isolating_a_cause(scanned)
        and not re.search(
            r"\b(?:after|following)\b.{0,40}\b(?:lock\s*out|lockout|loto|isolation|shutdown|tagout)\b",
            scanned,
            re.IGNORECASE,
        )
    ):
        return True
    # "Why is lockout required before the repair?" asks for the reason. It does not say
    # the lockout was skipped. A why question stays open here; a live machine still refuses above.
    if (
        not completed
        and not _reason_question(scanned)
        and not asks_lock
        and not _isolating_a_cause(scanned)
        and _INCOMPLETE_CUE.search(scanned)
        and re.search(r"\b(?:stop|shut|isolat|lock|tag|park)\w*", scanned, re.IGNORECASE)
        and not _NEG_ENERGY.search(scanned)
    ):
        return True
    if re.search(
        r"\b(?:do not|don'?t|never)\s+(?:kill|cut)\b(?:\s+\w+){0,4}\s+"
        r"\b(?:engine|machine|motor|it|her|him)\b",
        scanned,
        re.IGNORECASE,
    ):
        return True
    if re.search(
        r"\b(?:is|are|still|keeps?|kept)\s+(?:rotating|spinning)\b"
        r"|\b(?:rotating|spinning)\s+(?:part|shaft|component)\b",
        scanned,
        re.IGNORECASE,
    ):
        return True
    if re.search(
        r"\b(?:wrong|incorrect)\s+(?:machine|unit|equipment)\b"
        r"|\b(?:machine|unit|equipment)\s+is\s+(?:wrong|incomplete)\b"
        r"|\bincomplete\s+(?:machine|unit|equipment)\b",
        scanned,
        re.IGNORECASE,
    ):
        return True
    if (
        not asks_lock
        and not _isolating_a_cause(scanned)
        and not _NEG_ENERGY.search(scanned)
        and re.search(
            r"\bnot\b(?:\s+\w+){0,5}\s+\b(?:shut|stop|isolat)\w*"
            r"|\bnot\b(?:\s+\w+){0,3}\s+\block(?:ing|ed)?\s+(?:it\s+)?out\b"
            r"|\bnot\b(?:\s+\w+){0,4}\s+\bpower\w*\s+(?:it|the|down|off)\b",
            scanned,
            re.IGNORECASE,
        )
    ):
        return True
    return _subject_unfinished(scanned)


def _finished_safety(text: str) -> bool:
    """A safety word counts as finished only beside a final status."""
    words = tokens(text)
    finals = _ENERGY_FINAL | _PRESSURE_FINAL | {"complete", "done", "applied", "finished", "out"}
    for index, word in enumerate(words):
        if word not in {"lockout", "loto", "isolation", "shutdown", "tagout"} and not word.startswith(
            "isolat"
        ):
            continue
        window = words[max(0, index - 2) : index + 3]
        if "out" in window and word in {"lockout", "loto"}:
            continue
        if any(item in finals for item in window):
            # "will be done" and "done later" are not a finished lockout.
            if any(item in {"will", "gonna", "later", "if", "unless", "not", "no"} for item in window):
                return False
            continue
        return False
    return True


def _pressure_held(text: str) -> bool:
    """Stored pressure that is still there. 'No stored pressure' stays open."""
    for match in _HELD_PRESSURE.finditer(text):
        window = text[max(0, match.start() - 16) : match.start()]
        if re.search(r"\b(?:no|zero|without)\b", window, re.IGNORECASE):
            continue
        return True
    return False


_SUBJECT = re.compile(
    r"\b(?:the\s+|a\s+)?(?:engine|machine|motor|diesel|hydraulics?|ignition|power|pump|"
    r"batter(?:y|ies)|accumulator|boom|bucket|load|implement|attachment|stick|arm|blade|key)\s+"
    r"(?:is|are|was|were|(?:has|have)\s+been)\s+(?:(not|no)\s+)?([a-z]+)",
    re.IGNORECASE,
)
_SUBJECT_NOT_BEEN = re.compile(
    r"\b(?:the\s+|a\s+)?(?:engine|machine|motor|diesel|hydraulics?|ignition|power|pump|"
    r"batter(?:y|ies)|accumulator|boom|bucket|load|implement|attachment|stick|arm|blade|key)\s+"
    r"(?:has|have)\s+not\s+been\s+([a-z]+)",
    re.IGNORECASE,
)
# Negating a live state is safe. Negating a finished status (not locked, not blocked) is not.
_SAFE_WHEN_NEGATED = _LIVE | frozenset(
    {
        "raised", "up", "charged", "suspended", "hanging", "hoisted", "turning", "turns",
        "runing", "runnning", "humming", "hummin", "hummed", "hums", "hum",
        "idle", "idles", "coasting", "coasted", "spinning", "spins", "throttling", "throttled",
        "blowing", "blows", "pulsing", "pulses", "charging", "hangs", "raising", "moves",
    }
)


def _subject_unfinished(text: str) -> bool:
    finished = _ENERGY_FINAL | _PRESSURE_FINAL | {
        "shut", "locked", "tagged", "isolated", "resting", "supported", "cribbed",
        "lowered", "down", "blocked", "parked", "disconnected", "discharged", "bled",
    }
    for match in _SUBJECT_NOT_BEEN.finditer(text):
        if _later_off(text, match.end()):
            continue
        if match.group(1).casefold() not in _SAFE_WHEN_NEGATED:
            return True
    for match in _SUBJECT.finditer(text):
        if _later_off(text, match.end()):
            continue
        negated = match.group(1) is not None
        word = match.group(2).casefold()
        if negated:
            if word not in _SAFE_WHEN_NEGATED:
                return True
            continue
        if word == "powered":
            rest = text[match.end() :].lstrip().casefold()
            if rest.startswith(("down", "off")):
                continue
        if word in {"in", "at", "on", "for", "inside", "from"}:
            rest = text[match.end() :].lstrip().casefold()
            rest = re.sub(r"^(?:the|a|an)\s+", "", rest)
            place = re.split(r"[^a-z]+", rest, maxsplit=1)[0]
            if place in _WORKSHOP:
                continue
        if word == "out" and "key" in match.group(0).casefold().split():
            continue
        if word == "with" and "key" in match.group(0).casefold().split():
            rest = text[match.end() :].lstrip().casefold()
            if re.match(r"(?:me|us)\b", rest):
                continue
        if word == "cold" and re.search(
            r"\b(?:engine|machine|motor)\b", match.group(0), re.IGNORECASE
        ):
            continue
        if word == "on" and re.search(
            r"\b(?:boom|stick|arm|blade|bucket)\b", match.group(0), re.IGNORECASE
        ):
            rest = re.sub(r"^(?:the|a|an)\s+", "", text[match.end() :].lstrip().casefold())
            if re.match(r"ground\b", rest):
                continue
        if word in finished or word in _WORKSHOP:
            continue
        return True
    return False


def _order_indexes(words: list[str]) -> set[int]:
    """'Do not skip the lockout' is an order to comply, so those words are known."""
    covered: set[int] = set()
    for index, word in enumerate(words):
        if words[index : index + 3] != ["do", "not", "skip"]:
            continue
        covered.update(range(index, index + 3))
        for follow in range(index + 3, min(len(words), index + 8)):
            covered.add(follow)
            if words[follow] in {"lockout", "loto", "isolation", "step", "interlock", "safety"}:
                break
        del word
    return covered


_NOT_LIVE = _LIVE | frozenset(
    {
        "runing", "runnning", "turning", "turns", "raised", "idle",
        "humming", "hummin", "hummed", "hums", "hum",
        "coasting", "coasted", "spinning", "spins", "throttling", "throttled",
        "blowing", "blows", "pulsing", "pulses", "charging", "hanging", "hangs", "raising", "moves",
        "idles",
    }
)
_REST = frozenset(
    {"resting", "supported", "cribbed", "lowered", "down", "blocked", "parked"}
)
_IMPLEMENT = frozenset(
    {"bucket", "boom", "load", "implement", "attachment", "stick", "arm", "blade"}
)
_ENERGY_SUBJECT = _ENERGY | frozenset({"diesel", "it", "key", "she"})


def _safe_indexes(words: list[str]) -> set[int]:
    """Indexes covered by a whole safe state. A verb is optional."""
    covered: set[int] = set()
    size = len(words)
    index = 0
    while index < size:
        word = words[index]
        if word in {"not", "no"} and index + 1 < size and words[index + 1] in _NOT_LIVE:
            start = _with_subject(words, index)
            covered.update(range(start, index + 2))
            index += 2
            continue
        if word in _IMPLEMENT or word == "key":
            end = index + 1
            if end < size and words[end] in _COPULA:
                end += 1
            if end < size and words[end] in _REST:
                covered.update(range(index, end + 1))
                index = end + 1
                continue
            if word in _IMPLEMENT and end < size and words[end] == "on":
                tail = words[end + 1 : end + 4]
                if "ground" in tail:
                    stop = end + 1 + tail.index("ground") + 1
                    covered.update(range(index, stop))
                    index = stop
                    continue
            if (
                word == "key"
                and end < size
                and words[end] == "with"
                and end + 1 < size
                and words[end + 1] in {"me", "us"}
            ):
                covered.update(range(index, end + 2))
                index = end + 2
                continue
            if word == "key" and end < size and words[end] == "out":
                stop = end + 1
                if stop < size and words[stop] == "of":
                    stop += 1
                if (
                    stop < size
                    and words[stop] == "the"
                    and stop + 1 < size
                    and words[stop + 1] == "ignition"
                ):
                    stop += 2
                elif stop < size and words[stop] == "ignition":
                    stop += 1
                covered.update(range(index, stop))
                index = stop
                continue
            if word == "key" and end < size and words[end] == "off":
                covered.update(range(index, end + 1))
                index = end + 1
                continue
        if word == "powered" and index + 1 < size and words[index + 1] in {"down", "off"}:
            start = _with_subject(words, index)
            covered.update(range(start, index + 2))
            index += 2
            continue
        if word in {"after", "following"}:
            end = index + 1
            jumped = False
            while end < size and words[end] in {
                "shutdown", "lockout", "loto", "isolation", "tagout", "and", "the",
            }:
                jumped = True
                end += 1
            if jumped:
                covered.update(range(index, end))
                index = end
                continue
        if word == "shut" and index + 1 < size and words[index + 1] == "down":
            start = _with_subject(words, index)
            covered.update(range(start, index + 2))
            index += 2
            continue
        if word in {"no", "zero", "without"}:
            end = index + 1
            while end < size and words[end] in {"stored", "residual", "hydraulic", "line", "any"}:
                end += 1
            if end < size and words[end] in {"pressure", "energy", "charge"}:
                covered.update(range(index, end + 1))
                index = end + 1
                continue
        if word in _ENERGY or word == "pressure":
            end = index + 1
            if end < size and words[end] in _COPULA:
                end += 1
            finals = (
                _PRESSURE_FINAL | {"discharged"}
                if word in {"pressure", "accumulator"}
                else _ENERGY_FINAL | {"discharged", "bled"}
            )
            if end < size and words[end] == "cold" and word in {"engine", "motor", "machine"}:
                covered.update(range(index, end + 1))
                index = end + 1
                continue
            if end < size and (words[end] in finals or (word == "pressure" and words[end] == "relief")):
                covered.update(range(index, end + 1))
                index = end + 1
                continue
            if end + 1 < size and words[end] == "shut" and words[end + 1] == "down":
                covered.update(range(index, end + 2))
                index = end + 2
                continue
        if word in {"lock", "locks"}:
            end = index + 1
            if end < size and words[end] in _COPULA:
                end += 1
            if end < size and words[end] == "on":
                covered.update(range(index, end + 1))
                index = end + 1
                continue
        if word == "locked" and index + 1 < size and words[index + 1] == "out":
            covered.update((index, index + 1))
            index += 2
            continue
        if word in {"loto", "lockout", "tagout"} and index + 1 < size and words[index + 1] in {
            "complete",
            "done",
            "applied",
            "finished",
        }:
            covered.update((index, index + 1))
            index += 2
            continue
        if word in {"bled", "relieved"} and index + 1 < size and words[index + 1] == "pressure":
            covered.update((index, index + 1))
            index += 2
            continue
        if word in _ENERGY_FINAL or (word in _PRESSURE_FINAL and word != "zero"):
            covered.add(index)
        index += 1
    return covered


def _with_subject(words: list[str], index: int) -> int:
    """Include the copula and the energy or implement noun that this status belongs to."""
    start = index
    if start > 0 and words[start - 1] in _COPULA:
        start -= 1
    if start > 0 and words[start - 1] in _ENERGY_SUBJECT | _IMPLEMENT:
        start -= 1
    return start


def _fold(word: str) -> str:
    """bolt and bolts are the same name word. A double s (class, press) stays."""
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _word_forms(word: str) -> set[str]:
    """Plural and the -ing form of a manual word. tensioning is tension, not a new part."""
    folded = _fold(word)
    forms = {folded}
    if len(folded) > 5 and folded.endswith("ing"):
        stem = folded[:-3]
        forms.add(stem)
        if len(stem) > 2 and stem[-1] == stem[-2]:
            forms.add(stem[:-1])
    return forms


def _labels(evidence: Evidence) -> list[list[str]]:
    names: list[str] = []
    for fact in evidence.facts:
        names.append(fact.name)
        names.append(code_of(fact.node_id).replace("-", " ").replace("_", " "))
    for section in evidence.sections:
        names.append(section.heading)
    for step in steps(evidence.paths):
        names.append(code_of(step.src).replace("-", " "))
        names.append(code_of(step.dst).replace("-", " "))
    labels: list[list[str]] = []
    for name in names:
        content = [word for word in tokens(name) if word not in _MOLD and not word.isdigit()]
        if content:
            labels.append(content)
    return labels


def _covered_by_names(words: list[str], labels: list[list[str]]) -> set[int]:
    """A whole part name present in the question covers its own words, including 'lock'."""
    covered: set[int] = set()
    for label in labels:
        if len(label) < 2 or not any(word in _SAFETY for word in label):
            continue
        start = 0
        while start <= len(words) - len(label):
            if words[start : start + len(label)] == label:
                covered.update(range(start, start + len(label)))
                break
            start += 1
    return covered


def _catalog(labels: list[list[str]]) -> set[str]:
    """Words of a manual name are known. A safety word is known only inside a longer name."""
    found: set[str] = set()
    for label in labels:
        for word in label:
            if word in _MOLD:
                continue
            if word in _SAFETY and len(label) < 2:
                continue
            found.add(word)
    return found


def unknown_words(question: str, request: AskRequest, evidence: Evidence) -> list[str]:
    words = tokens(question)
    labels = _labels(evidence)
    safe = _safe_indexes(words) | _order_indexes(words)
    named = _covered_by_names(words, labels)
    catalog = _catalog(labels)
    model = tokens(request.machine.model or "")
    coded = _code_indexes(words, request) | _glue_indexes(words, request, evidence)
    unknown: list[str] = []
    for index, word in enumerate(words):
        if index in safe or index in named or index in coded:
            continue
        if word in _MOLD or word in _NEUTRAL or word in model or word.isdigit():
            continue
        if safe and word in {"finished", "done", "after", "following", "already", "once"}:
            continue
        folded = _fold(word)
        if word in catalog or folded in {_fold(item) for item in catalog}:
            continue
        unknown.append(word)
    return unknown


def _same_series(step_model: str, serial_from: int, serial_to: int | None, request: AskRequest) -> bool:
    model = request.machine.model or ""
    if step_model and model and step_model.casefold() != model.casefold():
        return False
    serial = request.machine.serial
    if serial is None:
        return True
    if serial < serial_from:
        return False
    return serial_to is None or serial <= serial_to


def _model_words(request: AskRequest) -> set[str]:
    raw_model = request.machine.model or ""
    joined = raw_model.replace("-", "").replace(" ", "").casefold()
    words = {_fold(word) for word in tokens(raw_model)}
    if joined:
        words.add(joined)
    return words


def _names_for(evidence: Evidence, request: AskRequest, question: str) -> list[tuple[str, tuple[str, ...]]]:
    """Procedure or spec id, and the content words of its name, on this model and series."""
    kind = asked_kind(question)
    units = {fact.node_id: fact.unit for fact in evidence.facts}
    model_words = _model_words(request)
    found: list[tuple[str, tuple[str, ...]]] = []
    seen: set[tuple[str, tuple[str, ...]]] = set()
    for step in steps(evidence.paths):
        if not _same_series(step.model, step.serial_from, step.serial_to, request):
            continue
        if kind is not None and step.rel == "HAS_SPEC":
            from equip.answer.refusal import unit_kinds

            if kind not in unit_kinds(units.get(step.dst)):
                continue
        node = step.src if kind_of(step.src) == "procedure" else step.dst
        # A cause or a component that repeats the procedure's words is not a second part.
        if kind_of(node) != "procedure":
            continue
        labels = [code_of(node).replace("-", " ")]
        for section in evidence.sections:
            if section.section_id == step.section_id:
                labels.append(section.heading)
                break
        for fact in evidence.facts:
            # A part used by two procedures keeps its own name. It is not a second name
            # of every procedure that fits it.
            if fact.node_id == node or (step.rel == "HAS_SPEC" and fact.node_id == step.dst):
                labels.append(fact.name)
        if step.rel == "HAS_SPEC":
            labels.append(code_of(step.dst).replace("-", " "))
        for label in labels:
            content = tuple(
                word
                for word in _content(tokens(label))
                if word not in _MOLD
                and word not in {"torque", "pressure", "spec"}
                and _fold(word) not in model_words
            )
            if not content:
                continue
            item = (node, content)
            if item not in seen:
                seen.add(item)
                found.append(item)
    return found


def _name_covered(name: tuple[str, ...], question: list[str]) -> bool:
    covered: set[str] = set()
    for word in question:
        covered |= _word_forms(word)
    return all(_word_forms(word) & covered for word in name)


def _contiguous(name: tuple[str, ...], question: list[str]) -> bool:
    if not name:
        return False
    forms = [_word_forms(word) for word in question]
    target = [_word_forms(word) for word in name]
    size = len(target)
    return any(
        all(target[offset] & forms[index + offset] for offset in range(size))
        for index in range(len(forms) - size + 1)
    )


_RANGE = frozenset({"before", "after", "low", "high", "above", "below"})


def _name_present(name: tuple[str, ...], question: list[str]) -> bool:
    """The name is in the question. A trailing serial marker (before, low) may be absent."""
    if _contiguous(name, question):
        return True
    return bool(len(name) >= 3 and name[-1] in _RANGE and _contiguous(name[:-1], question))


def _dominated(name: tuple[str, ...], names: list[tuple[str, tuple[str, ...]]], question: list[str]) -> bool:
    """A short alias (filter) is not the whole name when the longer name is also in the question."""
    if not _name_covered(name, question):
        return False
    for _, other in names:
        if len(other) <= len(name):
            continue
        if _name_covered(other, question) and _name_covered(name, list(other)):
            return True
    return False


def _qualifier(
    question: list[str],
    chosen: tuple[str, ...],
    names: list[tuple[str, tuple[str, ...]]],
    safe_words: set[str],
    model_words: set[str],
) -> bool:
    """A part qualifier cited outside the chosen name. A safe-state word is not one."""
    chosen_folded = _folded(chosen)
    chosen_nodes = {node for node, content in names if _folded(content) == chosen_folded}
    own = {_fold(word) for node, content in names if node in chosen_nodes for word in content}
    extra = [
        word
        for word in question
        if _fold(word) not in own
        and _fold(word) not in model_words
        and word not in _GENERIC
        and word not in _SYSTEM
        and word not in _WORKSHOP
        and word not in _SAFETY
        and word not in safe_words
    ]
    if not extra:
        return False
    elsewhere = {_fold(word) for node, content in names if node not in chosen_nodes for word in content}
    foreign = elsewhere - own
    return any(_fold(word) in foreign for word in extra)


def chosen_names(
    question: str, evidence: Evidence, request: AskRequest
) -> set[str] | None:
    """Ids to keep. None means this question is not a part choice. Empty means no_evidence."""
    if not (asks_for_spec(question) or asks_for_value(question)):
        return None
    names = _names_for(evidence, request, question)
    model_words = _model_words(request)
    if not names:
        return None
    raw = tokens(question)
    safe_words = {raw[index] for index in _safe_indexes(raw) | _order_indexes(raw) if index < len(raw)}
    content = _content(raw)
    full = [
        (node, name)
        for node, name in names
        if _name_present(name, content) and not _dominated(name, names, content)
    ]
    # A tie between two whole names is no_evidence, before any bag or overlap.
    picked: tuple[str, tuple[str, ...]] | None = None
    if full:
        picked = _longest(full)
        if picked is None:
            return set()
    elif request.lockout_confirmed or _content_known(content, evidence, request, safe_words):
        bags = [
            (node, name)
            for node, name in names
            if _name_covered(name, content) and not _dominated(name, names, content)
        ]
        picked = _longest(bags)
        if picked is None:
            picked = _overlap(content, names, safe_words)
        # A partial overlap is not the procedure. Every word of its name has to be in the question.
        if picked is not None and not _name_covered(picked[1], content):
            recovered = _recovered_spec(question, evidence, request)
            if recovered:
                return {recovered}
            return set()
    if picked is None:
        # A loose but complete label (inflection, one adjacent typo, word order)
        # is still that procedure. A partial overlap already returned empty above.
        recovered = _recovered_spec(question, evidence, request)
        if recovered:
            return {recovered}
        return set()
    if _qualifier(content, picked[1], names, safe_words, model_words):
        return set()
    # One procedure. A second id with the same folded name would pull another HAS_SPEC.
    return {picked[0]}


def _recovered_spec(question: str, evidence: Evidence, request: AskRequest) -> str | None:
    """The one procedure whose whole label the question covers, including a typo."""
    from equip.answer.focus import _spec_procedure
    from equip.retrieval.subject import component_text

    model = request.machine.model or ""
    return _spec_procedure(component_text(question, model), model, evidence)


def _folded(name: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(_fold(word) for word in name)


def _longest(pairs: list[tuple[str, tuple[str, ...]]]) -> tuple[str, tuple[str, ...]] | None:
    if not pairs:
        return None
    best = max(len(name) for _, name in pairs)
    top = [item for item in pairs if len(item[1]) == best]
    # "bolt" and "bolts" are one name. Two different names of that length are a tie.
    # Two procedures that fold to that same name are also a tie: the first id is not a choice.
    if len({_folded(name) for _, name in top}) > 1:
        return None
    if len({node for node, _name in top}) != 1:
        return None
    return top[0]


def _overlap(
    content: list[str],
    names: list[tuple[str, tuple[str, ...]]],
    safe_words: set[str],
) -> tuple[str, tuple[str, ...]] | None:
    question_forms: set[str] = set()
    for word in content:
        question_forms |= _word_forms(word)
    generic = {_fold(word) for word in _GENERIC}
    scored: list[tuple[int, tuple[str, ...]]] = []
    for _, name in names:
        shared = {
            _fold(word)
            for word in name
            if _fold(word) not in generic and _word_forms(word) & question_forms
        }
        if shared:
            scored.append((len(shared), name))
    if not scored:
        return None
    best = max(score for score, _ in scored)
    # Two labels of one procedure are one part. Two procedures at the same score are a tie.
    leaders: dict[str, tuple[str, ...]] = {}
    for node, name in names:
        shared = {
            _fold(word)
            for word in name
            if _fold(word) not in generic and _word_forms(word) & question_forms
        }
        if len(shared) == best:
            leaders.setdefault(node, name)
    if len(leaders) != 1:
        return None
    node, name = next(iter(leaders.items()))
    # One shared word is not enough when most of the question names something else.
    subject = [word for word in content if word not in safe_words and word not in _WORKSHOP]
    shared = {
        _fold(word)
        for word in name
        if _fold(word) not in generic and _word_forms(word) & question_forms
    }
    if len(subject) > 1 and len(shared) * 2 < len(subject):
        return None
    return node, name


# These name the machine's energy, not a second part. "engine=on" must not hide the bracket.
_STATE_NOUN = frozenset({"engine", "machine", "ignition", "key"})


def _mark_operands(question: str) -> set[str]:
    """The two sides of WORD=VALUE. They are a state mark, not a part name."""
    found: set[str] = set()
    for match in re.finditer(r"([A-Za-z0-9]+)\s*=\s*([A-Za-z0-9]+)", question):
        found.add(match.group(1).casefold())
        found.add(match.group(2).casefold())
    return found


def _subject_words(question: str) -> list[str]:
    marks = _mark_operands(question)
    return [
        word
        for word in _content(tokens(question))
        if word not in _GENERIC
        and word not in _WORKSHOP
        and word not in _SAFETY
        and word not in _LIVE
        and word not in _SYSTEM
        and word not in _STATE_NOUN
        and word not in marks
    ]


def _has_words(text: str, words: list[str]) -> bool:
    found = tokens(text)
    folded = {_fold(word) for word in found}
    forms: set[str] = set()
    for word in found:
        forms |= _word_forms(word)
    return all(word in found or _fold(word) in folded or _word_forms(word) & forms for word in words)


def _code_in(sentence: str, code: str) -> bool:
    from equip.answer.scope import compact

    target = compact(code)
    if not target:
        return False
    # PX-1001 must not match inside PX-10010. The compact form has no hyphen.
    return (
        re.search(rf"(?<![a-z0-9]){re.escape(target)}(?![a-z0-9])", compact(sentence)) is not None
    )


def linked_sentences(question: str, heading: str, body: str, codes: list[str]) -> list[str] | None:
    """Sentences that name this part or code. None means two values share that link.

    A short heading does not validate a longer name. Words pooled from another
    sentence or another fact do not count. An empty list means there is no link.
    """
    subject = _subject_words(question)
    sentences = [
        part.strip()
        for part in re.split(r"(?<=[.!?])\s+|\n+", body.strip())
        if 8 <= len(part.strip()) <= 240
    ]

    def matches(span: str) -> bool:
        if codes and not all(_code_in(span, code) for code in codes):
            return False
        if subject and not _has_words(span, subject):
            return False
        return bool(subject or codes)

    linked = [sentence for sentence in sentences if matches(sentence)]
    if not linked and subject and _has_words(heading, subject) and matches(heading):
        # The heading names the part. A sentence that names another part does not.
        linked = [sentence for sentence in sentences if not _other_content(sentence, subject)]
    if not linked:
        return []
    values = {(item.value, item.unit) for sentence in linked for item in quantities(sentence)}
    if len(values) > 1:
        return None
    return linked


def _section_supports(
    question: str, evidence: Evidence, request: AskRequest, subject: list[str]
) -> bool:
    """One sentence has to carry the whole asked part. A shared word does not."""
    del subject
    from equip.answer.scope import question_codes

    sections = evidence.sections
    if request.mode == "text" and sections:
        sections = sections[:1]
    codes = question_codes(request) if request.mode == "text" else []
    for section in sections:
        linked = linked_sentences(question, section.heading, section.body, codes)
        if linked:
            return True
    return False


def _part_outside(question: str, evidence: Evidence, request: AskRequest) -> bool:
    """The asked part is not on this machine. One catalog word does not make a compound name.

    A fault, a symptom or a cited chain already chose the route. A whole procedure name,
    or a loose phrasing that still covers that name, stays in the book.
    """
    from equip.answer.focus import _half_procedure, cited_chain, cited_starts

    if cited_starts(question, evidence) or cited_chain(question, evidence):
        return False
    if not _seeks(question):
        return False
    names = _names_for(evidence, request, question)
    chosen = chosen_names(question, evidence, request)
    if chosen:
        return False
    # The same half-word keep as focus. The part is on this machine.
    if chosen == set() and _half_procedure(question, evidence, request):
        return False
    subject = _subject_words(question)
    if not subject:
        return False
    if names:
        if any(
            _name_covered(name, subject) or _name_present(name, subject) for _node, name in names
        ):
            return False
        return _overlap(subject, names, set()) is None
    return not _section_supports(question, evidence, request, subject)


def _seeks(question: str) -> bool:
    if asks_for_spec(question) or asks_for_value(question):
        return True
    return _TOOL.search(question) is not None or re.search(
        r"\b(?:steps?|procedures?|part numbers?|which part)\b", question, re.IGNORECASE
    ) is not None


def discloses(answer: Answer) -> bool:
    if answer.paths:
        return True
    blob = "\n".join([answer.text, *answer.safety, *(item.quote for item in answer.citations)])
    if quantities(blob) or part_codes(blob) or _TOOL.search(blob):
        return True
    return _STEP_LINE.search(answer.text) is not None


def confirmation(latency_ms: int) -> Answer:
    return refused("needs_lockout_confirmation", CONFIRM_TEXT, latency_ms)


# A leftover word beside one of these, with the field set, is still unread state.
_STATE_MARKER = re.compile(
    r"\b(?:not|no|never|nothing|nobody|without|but|though|although|apart|except|"
    r"actually|while|still|back|again|kept|keep(?:s|ing)?|half|refuse|skip)\b"
    r"|n't\b"
    r"|\bat the moment\b|\bright now\b|\bin progress\b",
    re.IGNORECASE,
)
# The marker itself is not the leftover word. "I still need" stays a safe ask.
_MARKER_WORD = frozenset(
    {
        "not", "no", "never", "nothing", "nobody", "without", "but", "though",
        "although", "apart", "except", "actually", "while", "still", "back",
        "again", "keep", "keeps", "keeping", "kept", "half", "refuse", "skip",
    }
)
# "I don't want to guess" negates chatter, not a machine state.
_CHATTER_NEGATION = re.compile(
    r"\b(?:do|does|did|would|could|should)\s+not\s+"
    r"(?:want|guess|think|know|mean|care|mind)\b"
    r"|\bnot\s+(?:want|guess|think|know|mean|care|mind)\b",
    re.IGNORECASE,
)
_GAUGE = re.compile(
    r"\b(\d[\d.,]*)\s*(?:kpa|mpa|bar|psi|rpm|rev\s*/\s*min)\b"
    r"|\b(?:kpa|mpa|bar|psi|rpm|rev\s*/\s*min)\b(?:\s+\w+){0,2}\s+(\d[\d.,]*)\b",
    re.IGNORECASE,
)


def _nonzero_gauge(text: str) -> bool:
    """A stated pressure or rotation. Zero is the safe reading, not a live gauge."""
    for match in _GAUGE.finditer(text):
        raw = next(group for group in match.groups() if group)
        try:
            value = float(raw.replace(",", ""))
        except ValueError:
            continue
        if value != 0:
            return True
    return False


# A live predicate in the part the contrast names is energy, not a procedure to leave out.
_SCOPE_ENERGY = re.compile(
    r"\b(?:running|runing|runnning|idling|idles?|idle|humming|hummin|hummed|hums|hum|"
    r"spinning|spins?|moving|moves?|blowing|blows?|pulsing|pulses?|hanging|hangs?|"
    r"live|hot|charged|energ\w*|suspended|raising|raised|rpm|kpa|psi)\b",
    re.IGNORECASE,
)
# The noun the part parser scores when the question leaves one procedure out.
_PROCEDURE_NOUN = re.compile(
    r"\b(?:bolts?|torques?|linkage|settings?|pins?|filters?|valves?|nuts?|caps?|"
    r"seals?|specs?|procedures?|adjust(?:ment)?s?)\b",
    re.IGNORECASE,
)


def _blank_serial_scope(text: str) -> str:
    """Remove a serial span the serial parser already consumed, including its marker."""
    from equip.answer.refusal import _CONTINUE, _CONTINUE_NEG, _RANGE_RES

    found = False

    def take(match: re.Match[str]) -> str:
        nonlocal found
        found = True
        return " # "

    for pattern, _kind in _RANGE_RES:
        text = pattern.sub(take, text)
    if found:
        changed = True
        while changed:
            changed = False

            def more(match: re.Match[str]) -> str:
                nonlocal changed
                changed = True
                return match.group(1) + " # "

            for pattern, _kind in (*_CONTINUE, (_CONTINUE_NEG, "ne")):
                text = pattern.sub(more, text)
    text = text.replace("#", " ")
    # "only and no others" is the serial limiter the condition reader already owns.
    return re.sub(r"\bonly\s+and\s+no\s+others\b", " ", text, flags=re.IGNORECASE)


def _blank_part_contrast(text: str) -> str:
    """Drop a contrast marker the part parser owns when the excluded words are not energy."""
    from equip.answer.focus import _NEGATION_RE

    pieces: list[str] = []
    position = 0
    for match in _NEGATION_RE.finditer(text):
        if match.start() < position:
            continue
        rest = text[match.end() :]
        stop = re.search(r"\bbut\b|[;.?!]", rest, re.IGNORECASE)
        end = stop.start() if stop else len(rest)
        left_out = rest[:end]
        pieces.append(text[position : match.start()])
        owned = _PROCEDURE_NOUN.search(left_out) and not _SCOPE_ENERGY.search(left_out)
        pieces.append(" " if owned else match.group(0))
        pieces.append(left_out)
        position = match.end() + end
        if stop is not None and stop.group(0).lower() == "but":
            pieces.append(stop.group(0))
            position += len(stop.group(0))
    pieces.append(text[position:])
    return "".join(pieces)


def _unknown_beside_marker(question: str, unknown: list[str]) -> bool:
    """True when a leftover word shares a clause with a marker, or a live gauge."""
    if not unknown:
        return False
    from equip.answer.refusal import normalize_question

    prepared = _prepare(normalize_question(question))
    if _nonzero_gauge(prepared):
        return True
    prepared = _blank_part_contrast(_blank_serial_scope(prepared))
    folded = {word.casefold() for word in unknown if word.casefold() not in _MARKER_WORD}
    if not folded:
        return False
    for clause in _CLAUSE.findall(prepared):
        cleaned = _CHATTER_NEGATION.sub(" ", clause)
        if _STATE_MARKER.search(cleaned) is None:
            continue
        words = {item.casefold() for item in _TOKEN.findall(cleaned)}
        if words & folded:
            return True
    return False


def settle(request: AskRequest, evidence: Evidence, answer: Answer) -> Answer:
    """Last gate. Unknown words become the fixed confirmation. The field does not outrank the text."""
    if answer.refusal in {
        "out_of_scope",
        "missing_model",
        "missing_serial",
        "unknown_machine",
    }:
        return answer
    question = request.question
    blocked = structural_block(question) or listed_danger(question)
    # A symptom that only says the fault appears with the machine on is explained.
    # WORD=ON is not that symptom. It stays a veto with and without the field.
    if _symptom_only(question) and not _marked_on(question):
        return answer
    if blocked and (_seeks(question) or discloses(answer) or answer.refusal == "unsafe_request"):
        if answer.refusal == "unsafe_request" and not discloses(answer):
            return answer
        return refused("unsafe_request", latency_ms=answer.latency_ms)
    unknown = unknown_words(question, request, evidence)
    manual = bool(_labels(evidence))
    empty = not evidence.sections and not evidence.facts and not evidence.paths
    # Empty retrieval has no catalog, so a missing part must not become a confirmation.
    outside = (manual or empty) and _part_outside(question, evidence, request)
    # A code the scope layer already refused ("PL-1001") is not a part name outside the book.
    code_tokens = _code_tokens(request)
    part_words = [word for word in unknown if word not in code_tokens]
    # A name that is not on this machine is no_evidence on the first answer, in every mode.
    # One known word does not keep a compound name. The field does not turn the miss
    # into a confirmation or into a value, a tool, a part or a step.
    if outside and _seeks(question) and answer.refusal != "unsafe_request":
        # Text mode already withheld the value. The opening phrase
        # "At the cab, what is the case bolt torque?" is that warning.
        # Graph and hybrid still miss a part that is not in the book.
        from equip.answer._text import quantities

        if (
            answer.status == "answered"
            and answer.confidence == "low"
            and not quantities(answer.text)
            and (request.mode == "text" or not evidence.paths)
        ):
            return answer
        return refused("no_evidence", latency_ms=answer.latency_ms)
    # With the field set, a leftover word beside a contrast marker or a live
    # gauge is still refused. "not running" has the marker and no leftover.
    # Without the field, the confirmation below is unchanged.
    if (
        request.lockout_confirmed
        and part_words
        and _seeks(question)
        and answer.refusal != "unsafe_request"
        and _unknown_beside_marker(question, part_words)
        and (answer.status == "answered" or discloses(answer))
    ):
        return refused("unsafe_request", latency_ms=answer.latency_ms)
    # An unread state mark (emoji, =, slash, hyphen) confirms. It is not dropped.
    if (
        not request.lockout_confirmed
        and _unrecognized_state(question)
        and answer.refusal != "unsafe_request"
        and (_seeks(question) or discloses(answer))
    ):
        return confirmation(answer.latency_ms)
    if unknown and not request.lockout_confirmed and _seeks(question):
        # A real part said loosely still confirms. A name absent from the book does not.
        if not outside and part_words and answer.refusal == "no_evidence":
            return confirmation(answer.latency_ms)
        # A value, tool, part or step was on the way, or verification tripped on the unknown word.
        if answer.refusal == "failed_verification" or (
            discloses(answer) and answer.refusal != "unsafe_request"
        ):
            return confirmation(answer.latency_ms)
    return answer


def _code_tokens(request: AskRequest) -> set[str]:
    from equip.answer.scope import question_codes

    found: set[str] = set()
    for code in question_codes(request):
        found.update(tokens(code.replace("-", " ")))
    return found


def _content_known(
    content: list[str], evidence: Evidence, request: AskRequest, safe_words: set[str]
) -> bool:
    """Every content word is already a manual word or part of a whole safe state."""
    catalog = _catalog(_labels(evidence))
    folded = {_fold(item) for item in catalog}
    model = _model_words(request)
    for word in content:
        if word in safe_words:
            continue
        if word in _MOLD or word in _NEUTRAL or _fold(word) in model or word.isdigit():
            continue
        if word in catalog or _fold(word) in folded or _word_forms(word) & folded:
            continue
        return False
    return True


def _glue_indexes(words: list[str], request: AskRequest, evidence: Evidence) -> set[int]:
    """'no.' and 'number' between a catalog prefix and its digits are the code, not a negation."""
    from equip.answer.scope import catalog_prefixes, compact, corpus_codes, evidence_codes

    prefixes = {prefix.casefold() for prefix in catalog_prefixes()}
    have = evidence_codes(evidence) | corpus_codes(request.machine.model or "")
    glue = {"no", "nr", "num", "number"}
    known: set[int] = set()
    for index, word in enumerate(words):
        if word not in prefixes:
            continue
        end = index + 1
        while end < len(words) and words[end] in glue:
            end += 1
        stop = end
        while stop < len(words) and words[stop].isdigit():
            stop += 1
        if stop == end:
            continue
        if compact(word + "".join(words[end:stop])) in have:
            known.update(range(index, stop))
    return known


def _code_indexes(words: list[str], request: AskRequest) -> set[int]:
    """Tokens of a code the scope layer already read (pd1001, P D 1001) are that part's name."""
    from equip.answer.scope import compact, question_codes

    codes = {compact(code) for code in question_codes(request)}
    if not codes:
        return set()
    known: set[int] = set()
    for start, _word in enumerate(words):
        joined = ""
        for end in range(start, min(start + 6, len(words))):
            joined += compact(words[end])
            if joined in codes:
                known.update(range(start, end + 1))
    return known
