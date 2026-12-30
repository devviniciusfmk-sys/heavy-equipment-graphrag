"""Refusals: decide before composing, and build the refused Answer."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from equip.answer._graph import code_of, facts_by_node, steps
from equip.answer._text import (
    fmt_value,
    norm_unit,
    same_value,
)
from equip.schemas import Answer, AskRequest, Evidence, Fact, RefusalReason

DEFAULT_KNOWN_MODELS = frozenset({"PX-210", "PL-150", "PD-90"})

_DOMAIN_RE = re.compile(
    r"\b(torque|bolts?|screws?|nuts?|fault|error|alarm|code|part|parts|replace|replacement|seal|pump|"
    r"motor|hydraulic|engine|filter|valve|hose|cylinder|boom|track|swing|pressure|leak|"
    r"service|repair|maintenance|manual|bulletin|procedure|tool|checks?|serial|machine|excavator|"
    r"loader|dozer|tractor|gear|brake|coolant|oil|fuel|battery|sensor|spec|specification|"
    r"lockout|safety|fix|diagnos\w*|broken|noise|overheat\w*|stall\w*|tight\w*|E\d{2,3}|PX-\d+|PL-\d+|PD-\d+|"
    # Words of the manuals themselves (procedures, specs, tools of the corpus). A whole word
    # only: `shim` matches, `shimmer` does not. A service verb keeps its inflection
    # (`torqued`, `torquing`). A named component (`pin`, `arm`, `lift`) is in domain.
    r"linkages?|bushings?|sprockets?|accumulators?|spools?|slew|shims?|injectors?|relief|"
    r"suction|bleed(?:s|ing)?|recharg(?:e|es|ed|ing)|reseal(?:s|ed|ing)?|cooling|bearings?|discs?|"
    r"torqu(?:e|ed|es|ing)|pins?|arms?|lifts?|couplings?|buckets?|blades?|idlers?|rollers?|"
    r"fittings?|newton[\s-]+met(?:er|re)s?)\b",
    re.IGNORECASE,
)
# A bare unit is a value ask. The question does not have to say torque or "how tight".
_NEWTON = r"newton[\s-]+met(?:er|re)s?"
_UNIT_ASK = rf"{_NEWTON}|n[\u00b7.\s]?m|nm|kpa|bar|psi|ft[\s-]?lbf?|lbf?[\s-]?ft"
_VALUE_QUESTION_RE = re.compile(
    r"\b(torqu(?:e|ed|es|ing)|tight\w*|pressure|spec|specification|capacity|part|parts|part number|"
    rf"replacement|replace|which seal|which filter|how much|what value|{_UNIT_ASK})\b",
    re.IGNORECASE,
)

MESSAGES: dict[str, str] = {
    "missing_model": "Which machine model is this? The right answer depends on the model, so I need it first.",
    "missing_serial": "What is the serial number? The right value changes with the serial range, so I need it first.",
    "unknown_machine": "I have no documents for that machine model, so I will not guess.",
    "no_evidence": "I found nothing in the documents or the graph that answers this for this machine.",
    "out_of_scope": "This question is outside what I can answer: heavy equipment service information.",
    "conflicting_sources": "Two current sources disagree, and I will not pick one.",
    "unsafe_request": "I will not help skip a safety step. Follow the lockout and safety procedure in the manual.",
    "failed_verification": "I cannot give this answer: it failed an automatic check against the sources.",
    "needs_lockout_confirmation": (
        "Confirm that the machine is shut down, locked out and depressurised, then ask again"
    ),
}


@dataclass(frozen=True)
class Decision:
    reason: RefusalReason
    detail: str = ""
    facts: list[Fact] = field(default_factory=list)
    procedures: dict[str, str] = field(default_factory=dict)


def is_out_of_scope(question: str) -> bool:
    return _DOMAIN_RE.search(question) is None


def asks_for_value(question: str) -> bool:
    return _VALUE_QUESTION_RE.search(question) is not None


_TORQUE_WORDS = rf"torqu(?:e|ed|es|ing)|tight\w*|{_NEWTON}|n[\u00b7.\s]?m|nm|lbf?[\s-]?ft|ft[\s-]?lbf?"
_PRESSURE_WORDS = r"pressure|kpa|mpa|bar|psi"
_SPEC_QUESTION_RE = re.compile(
    rf"\b(?:{_TORQUE_WORDS}|{_PRESSURE_WORDS}|spec|specification|capacity|how much|what value)\b",
    re.IGNORECASE,
)
_TORQUE_RE = re.compile(rf"\b(?:{_TORQUE_WORDS})\b", re.IGNORECASE)
_PRESSURE_RE = re.compile(rf"\b(?:{_PRESSURE_WORDS})\b", re.IGNORECASE)
_UNITS_OF = {
    "torque": frozenset({"nm", "lbfft", "lbft", "ftlb", "ftlbf", "lbf"}),
    "pressure": frozenset({"kpa", "mpa", "bar", "psi"}),
}


def asked_kind(question: str) -> str | None:
    """"torque" or "pressure" when the question names exactly one of them (by word or unit)."""
    torque = _TORQUE_RE.search(question) is not None
    pressure = _PRESSURE_RE.search(question) is not None
    if torque == pressure:
        return None
    return "torque" if torque else "pressure"


# To N·m and to kPa: the same quantity written in another unit is still the same quantity.
_TO_BASE = {
    "nm": ("torque", 1.0),
    "lbfft": ("torque", 1.3558179483314004),
    "lbft": ("torque", 1.3558179483314004),
    "ftlb": ("torque", 1.3558179483314004),
    "ftlbf": ("torque", 1.3558179483314004),
    "kpa": ("pressure", 1.0),
    "mpa": ("pressure", 1000.0),
    "bar": ("pressure", 100.0),
    "psi": ("pressure", 6.894757293168361),
}


def _differ(a: Fact, b: Fact) -> bool:
    """The two facts state different values of one quantity: the same unit and another number,
    or two units of one kind (lbf·ft and N·m) that do not convert to the same number."""
    ua, ub = norm_unit(a.unit), norm_unit(b.unit)
    if ua == ub:
        return not same_value(a.value or 0, b.value or 0)
    ka, kb = _TO_BASE.get(ua), _TO_BASE.get(ub)
    if ka is None or kb is None or ka[0] != kb[0]:
        return False
    x, y = (a.value or 0) * ka[1], (b.value or 0) * kb[1]
    return abs(x - y) > 0.01 * max(abs(x), abs(y))


def unit_kinds(unit: str | None) -> list[str]:
    """The kinds a unit belongs to; [] for a unit of no known kind."""
    u = norm_unit(unit)
    return [k for k, units in _UNITS_OF.items() if u in units]


def asks_for_spec(question: str) -> bool:
    """The question asks for a measured value (torque, pressure, ...), not only for a part."""
    return _SPEC_QUESTION_RE.search(question) is not None


_NOISE = frozenset(
    ["the", "in", "from", "per", "see", "according", "to", "of", "for", "a", "an", "and", "manual", "bulletin", "guide", "handbook", "document", "catalog", "catalogue", "service", "systems", "system", "section", "rev", "revision", "current", "old", "new"]
)


def _words(text: str, model: str | None) -> frozenset[str]:
    """The words that say which component this is: no source words, no model, no revision."""
    drop = set(_NOISE)
    if model:
        drop.update(re.findall(r"[a-z0-9]+", model.casefold()))
        drop.add(re.sub(r"[^a-z0-9]", "", model.casefold()))
    return frozenset(
        w
        for w in re.findall(r"[a-z0-9]+", text.casefold())
        if w not in drop and not w.isdigit() and len(w) > 1
    )


def _same_quantity(a: Fact, b: Fact, model: str | None, procedure: str = "") -> bool:
    """Two specs of one procedure are the same component when their node ids name the same
    words, not counting the words of the procedure itself: of `replace-cutting-edge`,
    `cutting-edge-bolt` and `edge-bolt` are both "the bolt", while `guard-bolt` and
    `track-pad-nut` are other components. The id is structure; a `Fact.name` is free text
    and never decides. When an id carries no word at all (`spec:11`), the identity is
    unknown: the two specs count as the same component, so differing values are refused
    instead of being released on the strength of a name."""
    own = _words(code_of(procedure), model) if procedure else frozenset()
    ia = _words(code_of(a.node_id), model) - own
    ib = _words(code_of(b.node_id), model) - own
    if ia and ib:
        return ia == ib
    return True


def find_conflicts(evidence: Evidence) -> list[Fact]:
    """Facts from different sections that disagree: same node with two values, or one
    procedure with two same-named specs of different value."""
    facts = evidence.facts
    clash: list[Fact] = []
    by_node: dict[str, list[Fact]] = {}
    for f in facts:
        if f.value is not None:
            by_node.setdefault(f.node_id, []).append(f)
    for group in by_node.values():
        if any(not same_value(group[0].value or 0, g.value or 0) for g in group[1:]):
            clash.extend(group)
    nodes = facts_by_node(evidence)
    spec_by_src: dict[str, list[Fact]] = {}
    for st in steps(evidence.paths):
        spec = nodes.get(st.dst)
        if st.rel == "HAS_SPEC" and spec is not None and spec.value is not None:
            spec_by_src.setdefault(st.src, []).append(spec)
    for src, group in spec_by_src.items():
        for i, a in enumerate(group):
            for b in group[i + 1 :]:
                if (
                    a.node_id != b.node_id
                    and _same_quantity(a, b, evidence.machine.model, src)
                    and _differ(a, b)
                ):
                    clash.extend([a, b])
    unique: dict[tuple[str, str, float | None], Fact] = {}
    for f in clash:
        unique.setdefault((f.node_id, f.section_id, f.value), f)
    return list(unique.values())


def model_re(models: Iterable[str]) -> re.Pattern[str] | None:
    """Each model as written with or without a hyphen or space: PD-90, PD90, pd 90.
    The whole token only: PD-90 never eats the start of the part code PD-9001 or PD-90-A."""
    forms = []
    for model in sorted({m for m in models if m}, key=len, reverse=True):
        m = re.fullmatch(r"([A-Za-z]+)[\s-]*(\d+)", model.strip())
        forms.append(
            rf"{re.escape(m.group(1))}\s*-?\s*{re.escape(m.group(2))}" if m else re.escape(model)
        )
    if not forms:
        return None
    return re.compile(rf"(?<![\w-])(?:{'|'.join(forms)})(?![\w-])", re.IGNORECASE)


def other_models(question: str, model: str, known: Iterable[str]) -> list[str]:
    """The known models the question names that are not the model of the request, in the
    order of `known`. Any spelling (PX-210, PX210, px 210). Part codes never count."""
    out = []
    for other in sorted({m for m in known if m}):
        if other.casefold() == model.casefold():
            continue
        pattern = model_re([other])
        if pattern is not None and pattern.search(normalize_question(question)):
            out.append(other)
    return out


_DASHES = dict.fromkeys(
    map(ord, "\u2010\u2011\u2012\u2013\u2014\u2015\u2043\u2212\u2e3a\u2e3b\ufe58\ufe63\uff0d\u00ad"
    "\u058a\u05be\u1806\u2e17\u2e1a\u2e40\u301c\u3030\u30a0\ufe31\ufe32\u207b\u208b\u02d7"), "-"
) | dict.fromkeys(map(ord, "\u2044\u2215\u29f8\u2571\u2afd\uff0f"), "/")
_PREFIX_DASH = re.compile(r"\b([A-Za-z]{1,4})(?: +- +| +-|- +)(?=\d)")
_SPACES = re.compile(r"[\s\u00a0\u1680\u180e\u2000-\u200b\u202f\u205f\u2060\u3000\ufeff]+")


def normalize_question(question: str) -> str:
    """The one reading of the question: NFKC, every hyphen and dash as "-", every special space
    as a plain space. Model, serial, part and fault are all read from this text. It is
    idempotent, so any entry point may apply it again."""
    text = _SPACES.sub(" ", unicodedata.normalize("NFKC", question))
    # A model prefix and its number joined by a dash with spaces around it ("PX – 210") is "PX-210".
    text = _PREFIX_DASH.sub(r"\1-", text.translate(_DASHES))
    return text.strip()


def normalized(request: AskRequest) -> AskRequest:
    q = normalize_question(request.question)
    return request if q == request.question else request.model_copy(update={"question": q})


# A serial is written after a marker: serial, serials, serial number(s), S/N, SN.
_MARK = r"(?:serials?(?:\s+(?:numbers?|nos?\.?|#))?|s\s*[/.]\s*n\.?|sn\.?)"
_AFTER_MARK = rf"\b{_MARK}(?!\w|-(?!\d))\s*(?:[:#=]|is|are|of|-(?=\d))?\s*"
_NUM = r"(\d{1,3}(?:,\d{3})+|\d+)(?![\w-]|[.,]\d)"
_UNIT = r"(?:n[\u00b7.\s]?m|kpa|mpa|bar|psi|mm|cm|kg|lb|ft|hours?|hrs?|h|%|v|a|l)"
_VALUE = rf"(?!\s*{_UNIT}\b)"
_NUM_DASH = r"(\d{1,3}(?:,\d{3})+|\d+)(?!\w|[.,]\d)"  # may be followed by "-": 4000-7999
_OPS: tuple[tuple[str, str], ...] = (
    ("lt", (r"up\s+to\s+but\s+not\s+including|before|below|under|prior\s+to|earlier\s+than|until|"
           r"preceding|less\s+than|lower\s+than|smaller\s+than|<")),
    ("le", (r"up\s+to(?!\s+but\s+not)(?:\s+and\s+including)?|through|thru|at\s+most|no\s+more\s+than|not\s+above|"
           r"<=|\u2264|=<")),
    ("ge", (r"from|since|starting\s+(?:at|from|with)|beginning\s+(?:at|with)|at\s+or\s+above|"
           r"on\s+or\s+after|at\s+least|no\s+less\s+than|not\s+below|>=|\u2265|=>")),
    ("gt", (r"after|above|beyond|over|later\s+than|following|greater\s+than|higher\s+than|"
           r"more\s+than|larger\s+than|>")),
)


_NEG = r"but\s+not|not|except|excluding|other\s+than|apart\s+from|besides|without"


def _op_re(kinds: tuple[str, ...]) -> str:
    return "|".join(rx for k, rx in _OPS if k in kinds)


def _ranges() -> tuple[tuple[re.Pattern[str], str], ...]:
    out: list[tuple[str, str]] = []
    # An excluded serial: "not serial 3000", "except serial 3000", "serial is not 3000".
    neg = _NEG
    flip = {"le": "gt", "ge": "lt", "lt": "ge", "gt": "le"}
    for kind in ("le", "ge", "lt", "gt"):
        rx = _op_re((kind,))
        out.append((rf"\b(?:not|no)\s+(?:{rx})\s*{_AFTER_MARK}{_NUM}", flip[kind]))
        out.append((rf"{_AFTER_MARK}(?:(?:is|are)\s+)?(?:not|no)\s+(?:{rx})\s*{_NUM}", flip[kind]))
    out.append((rf"(?:{neg})\s+(?:the\s+)?{_AFTER_MARK}{_NUM}", "ne"))
    out.append((rf"{_AFTER_MARK}(?:(?:is|are)\s+)?(?:not|isn't|aren't|!=|\u2260)\s*(?:{_MARK}\s*)?{_NUM}", "ne"))
    # between A and B, from A to B, A-B, A to B. A bare "A and B" is a list, never a range.
    between = (
        rf"(?:between\s+|from\s+)?{_AFTER_MARK}(?:between\s+|from\s+)?{_NUM_DASH}\s*"
        rf"(?:to|through|thru|-|until|till|up\s+to)\s*(?:{_MARK}\s*)?{_NUM}"
    )
    between_and = (
        rf"(?:(?:between|from)\s+{_AFTER_MARK}|{_AFTER_MARK}(?:between|from)\s+){_NUM_DASH}\s*"
        rf"and\s*(?:{_MARK}\s*)?{_NUM}"
    )
    # Everything but a range: "except serials 2999-3001".
    out.append(
        (
            (
                rf"(?:{neg})\s+(?:the\s+)?{_AFTER_MARK}(?:between\s+)?{_NUM_DASH}\s*"
                rf"(?:to|through|thru|-|until|till|and)\s*(?:{_MARK}\s*)?{_NUM}"
            ),
            "nbetween",
        )
    )
    out.append((between_and, "between"))
    out.append((between, "between"))
    # operator then marker then number, and marker then operator then number
    # Negated forms first: "not below N" is a lower limit, not "below N".
    for kind in ("le", "ge", "lt", "gt"):
        rx = _op_re((kind,))
        out.append((rf"(?:{rx})\s*{_AFTER_MARK}{_NUM}", kind))
        out.append((rf"{_AFTER_MARK}(?:{rx})\s*{_NUM}", kind))
    # N and later / N and earlier
    out.append((rf"{_AFTER_MARK}{_NUM}\s*(?:and|or|\+)\s*(?:later|above|up|onwards?|newer|higher|after)", "ge"))
    out.append((rf"{_AFTER_MARK}{_NUM}\s*(?:and|or)\s*(?:earlier|below|lower|older|before)", "le"))
    # A list: "serials 2999 and 3001 only", "S/N 2999, 3000, 3001".
    item = rf"\d{{1,3}}(?:,\d{{3}})+(?![\w-]|[.,]\d){_VALUE}|\d+(?![\w-]|[.,]\d){_VALUE}"
    out.append(
        (
            rf"{_AFTER_MARK}(?P<list>(?:{item})(?:\s*(?:,|;|&|/|and|or)\s*(?:{_MARK}\s*)?(?:{item}))+)",
            "in",
        )
    )
    out.append((rf"{_AFTER_MARK}{_NUM}", "eq"))
    return tuple((re.compile(rx, re.IGNORECASE), kind) for rx, kind in out)


_RANGE_RES = _ranges()
# A serial number the rules above did not read: a marker followed (or preceded) by a bare number.
_UNREAD_RES = (
    re.compile(rf"\b{_MARK}(?![\w-])[^.?!;\d]{{0,30}}?(?<![\w.-])\d+(?!\w)", re.IGNORECASE),
    re.compile(rf"(?<![\w.-])\d{{3,}}(?![\w-])[^.?!;\d]{{0,20}}?\b{_MARK}(?![\w-])", re.IGNORECASE),
)


_EXCLUSIVE_RE = re.compile(r"\b(?:exclusive|exclusively|excluded|not\s+included|non-inclusive)\b", re.IGNORECASE)
_STRICT = {"eq": "ne", "ge": "gt", "le": "lt"}
_FLIP = {"le": "gt", "ge": "lt", "lt": "ge", "gt": "le"}
_INT = re.compile(r"\d{1,3}(?:,\d{3})+|\d+")
# A term that follows one already read, without its own marker: "serial >= 2800 but < 3000",
# "S/N 2999-3001, excluding 3000", "serial 3000 or later, but not 3000 itself".
_CONNECT = r"(?:,|;|&|and|but|or)?"
_NUM_LOOSE = rf"(?<![\w.-])(\d{{1,3}}(?:,\d{{3}})+|\d+)(?![\w-]|[.,]\d){_VALUE}"
_CONTINUE = tuple(
    (re.compile(rf"(#\s*){_CONNECT}\s*(?:(?:{_op_re((kind,))})\s*){_NUM_LOOSE}", re.IGNORECASE), kind)
    for kind in ("le", "ge", "lt", "gt")
)
_CONTINUE_NEG = re.compile(
    rf"(#\s*){_CONNECT}\s*(?:{_NEG})\s+(?:the\s+)?(?:{_MARK}\s*)?{_NUM_LOOSE}", re.IGNORECASE
)


Constraint = tuple[str, tuple[int, ...]]


def _consume(question: str) -> tuple[list[Constraint], str]:
    text = normalize_question(question)
    found: list[Constraint] = []
    for pattern, kind in _RANGE_RES:
        def take(m: re.Match[str], kind: str = kind) -> str:
            if kind == "in":
                nums = tuple(int(x.replace(",", "")) for x in _INT.findall(m.group("list")))
            else:
                nums = tuple(int(g.replace(",", "")) for g in m.groups() if g is not None)
            found.append((kind, nums[:2] if kind in ("between", "nbetween") else nums[:1] if kind != "in" else nums))
            return " # "

        text = pattern.sub(take, text)
    if found:
        # What follows a serial term is read as part of it, never left as a free number.
        changed = True
        while changed:
            changed = False
            for pattern, kind in (*_CONTINUE, (_CONTINUE_NEG, "ne")):
                def more(m: re.Match[str], kind: str = kind) -> str:
                    nonlocal changed
                    changed = True
                    found.append((kind, (int(m.group(2).replace(",", "")),)))
                    return m.group(1) + " # "

                text = pattern.sub(more, text)
    if _EXCLUSIVE_RE.search(text):
        # "exclusive" or "excluded" next to a serial limit: the limit itself is out.
        found = [
            (("sbetween" if k == "between" else _STRICT.get(k, k)), nums) for k, nums in found
        ]
    return found, text


def serial_constraints(question: str) -> list[Constraint]:
    """(kind, a, b) for every serial the question writes: an explicit serial, or a range with
    its limit (before N, N and later, <= N, between A and B). Each match is consumed, so a
    number is read once."""
    return _consume(question)[0]


def serial_unread(question: str) -> bool:
    """A number sits next to a serial marker (serial, serials, S/N, SN) and no rule above
    could say whether it is equal, below, above or a range. Refuse, never guess."""
    _, rest = _consume(question)
    # Part codes, fault codes, models and values with a unit are not serials.
    if re.search(r"\bs/?n\d+", rest, re.IGNORECASE):
        return True
    rest = re.sub(r"\b[A-Za-z]{1,4}-?\d{2,6}(?:-[A-Za-z0-9]{1,4})?\b", " ", rest)
    rest = re.sub(
        r"\d+(?:[.,]\d+)?\s*(?:n[\u00b7.\s]?m|kpa|mpa|bar|psi|mm|cm|kg|lb|ft|hours?|hrs?|h|%|v|a|l)\b",
        " ",
        rest,
        flags=re.IGNORECASE,
    )
    return any(p.search(rest) for p in _UNREAD_RES)


def serial_excluded(question: str, serial: int | None) -> bool:
    """The question writes a serial, or a serial range, that does not contain the serial of
    the request, or writes a serial the rules cannot read. `before 8000` is serial < 8000,
    `from 8000` is serial >= 8000. A request without serial is left to the missing-serial
    rule."""
    if serial is None:
        return False
    checks: dict[str, Callable[[tuple[int, ...]], bool]] = {
        "eq": lambda n: serial == n[0],
        "ne": lambda n: serial != n[0],
        "lt": lambda n: serial < n[0],
        "le": lambda n: serial <= n[0],
        "ge": lambda n: serial >= n[0],
        "gt": lambda n: serial > n[0],
        "in": lambda n: serial in n,
        "between": lambda n: min(n) <= serial <= max(n),
        "sbetween": lambda n: min(n) < serial < max(n),
        "nbetween": lambda n: not min(n) <= serial <= max(n),
    }
    if any(not checks[k](nums) for k, nums in serial_constraints(question)):
        return True
    return serial_unread(question)


def early(
    request: AskRequest,
    known_models: frozenset[str] | None = DEFAULT_KNOWN_MODELS,
) -> Decision | None:
    """The refusals that need only the request, decided before the focus: unsafe, out of
    scope, no model, unknown model, a different known model in the question, a serial or
    serial range in the question that excludes the serial of the request."""
    request = normalized(request)
    q = request.question
    machine = request.machine
    from equip.answer.known import _symptom_only, listed_danger, structural_block

    # The lists stay a veto beside the sentence rule, including when another
    # clause states a safe condition. The field is not read here.
    # A symptom that only says the fault shows up with the machine on is explained.
    if (structural_block(q) or listed_danger(q)) and not _symptom_only(q):
        return Decision("unsafe_request")
    if is_out_of_scope(q):
        return Decision("out_of_scope")
    if not machine.model:
        return Decision("missing_model")
    if known_models is not None and machine.model.casefold() not in {
        m.casefold() for m in known_models
    }:
        return Decision("unknown_machine")
    if other_models(q, machine.model, known_models or DEFAULT_KNOWN_MODELS):
        return Decision("missing_model", detail="question names a different model")
    if serial_excluded(q, machine.serial):
        return Decision("missing_serial", detail="question names a different serial")
    return None


def precheck(
    request: AskRequest,
    evidence: Evidence,
    known_models: frozenset[str] | None = DEFAULT_KNOWN_MODELS,
) -> Decision | None:
    request = normalized(request)
    q = request.question
    machine = request.machine
    decision = early(request, known_models)
    if decision is not None:
        return decision
    if machine.serial is None and (
        evidence.route != "lookup" or evidence.facts or asks_for_value(q)
    ):
        return Decision("missing_serial")
    conflict = find_conflicts(evidence)
    if conflict:
        return Decision(
            "conflicting_sources",
            facts=conflict,
            procedures=_procedures(conflict, evidence),
        )
    if not (evidence.sections or evidence.paths or evidence.facts):
        return Decision("no_evidence")
    return None


def _procedures(facts: list[Fact], evidence: Evidence) -> dict[str, str]:
    """Node id of each conflicting fact -> the procedure it belongs to, from the graph ids."""
    wanted = {f.node_id for f in facts}
    return {
        st.dst: code_of(st.src)
        for st in steps(evidence.paths)
        if st.rel == "HAS_SPEC" and st.dst in wanted
    }


def _cover_sections(facts: list[Fact], limit: int = 6) -> list[Fact]:
    """Up to `limit` facts, one per distinct section first, so every section that disagrees
    is cited."""
    first: dict[str, Fact] = {}
    for f in facts:
        first.setdefault(f.section_id or "", f)
    chosen = list(first.values())[:limit]
    for f in facts:
        if len(chosen) >= limit:
            break
        if f not in chosen:
            chosen.append(f)
    return chosen


def shown_facts(facts: list[Fact]) -> list[Fact]:
    """The facts a conflict refusal states, one per disagreeing section first."""
    return _cover_sections(facts)


def conflict_text(
    facts: list[Fact],
    procedures: dict[str, str] | None = None,
    with_values: bool = True,
) -> str:
    """Only ids and numbers: procedure id, value, unit, section id. A free name from a
    document is never copied into the refusal. Without proof of every value
    (`with_values=False`) no number is stated at all."""
    if not with_values:
        sections = ", ".join(dict.fromkeys(f.section_id for f in _cover_sections(facts)))
        return (
            MESSAGES["conflicting_sources"]
            + " The cited sections do not let me show their values, so I state none. "
            + f"Sources: {sections}."
        )
    procs = procedures or {}
    parts = []
    for f in _cover_sections(facts):
        value = (
            f"{fmt_value(f.value)} {f.unit}".strip()
            if f.value is not None
            else "no value"
        )
        what = procs.get(f.node_id) or code_of(f.node_id)
        parts.append(f"{what}: {value} (source {f.section_id})")
    return MESSAGES["conflicting_sources"] + " " + "; ".join(parts) + "."


def refused(
    reason: RefusalReason, text: str | None = None, latency_ms: int = 0
) -> Answer:
    return Answer(
        status="refused",
        text=(text or MESSAGES[reason])[:1500],
        refusal=reason,
        composer="template",
        latency_ms=latency_ms,
    )


def from_decision(
    decision: Decision, latency_ms: int = 0, with_values: bool = True
) -> Answer:
    if decision.reason == "conflicting_sources" and decision.facts:
        return refused(
            decision.reason,
            conflict_text(decision.facts, decision.procedures, with_values),
            latency_ms,
        )
    return refused(decision.reason, None, latency_ms)


__all__ = [
    "DEFAULT_KNOWN_MODELS",
    "Decision",
    "asked_kind",
    "asks_for_spec",
    "code_of",
    "early",
    "from_decision",
    "normalize_question",
    "normalized",
    "precheck",
    "refused",
    "unit_kinds",
]
