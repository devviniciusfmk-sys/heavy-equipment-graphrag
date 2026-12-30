"""One rule, two levels: the answer must be about what the question cites.

Level 1, the identifier. Every code with a letter and a number in the question (a part, a
fault, a model, a bulletin) must exist in the ORIGINAL evidence of this machine and serial. The
old part of a documented replacement exists there too, as the start of its chain. A code that
does not exist is refused before the focus chooses by words: `missing_model` when it looks like
a model, `no_evidence` otherwise. The model of the request, the serial and a number with a unit
are not codes.

Level 2, the name of a component or of a source. The words that name WHAT the question asks
about (the words before the quantity: "cab bolt torque"; the object after it: "torque for the
swing motor", "which part replaces cab"; the source: "in the 2019 manual") must be in the
procedure, the cited sections, the nodes of the paths or the names of the cited documents.
A word that is in none of them means the answer is about something else. The answer then has
confidence `low` and says it in one line per word: `The cited sections do not mention "cab".`.
Other words of the question (how it is asked) are not checked.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterable
from pathlib import Path

from equip.answer._graph import code_of, steps
from equip.answer.focus import (
    _KIND_OF_ANSWER,
    _STOP,
    _lookup_text,
    _split_negated,
    _stem,
    _without_machine,
    _without_safe_state,
)
from equip.answer.refusal import Decision, model_re, normalize_question, serial_constraints
from equip.retrieval.spec_terms import NATIVE_UNIT, label_terms, transpositions
from equip.retrieval.subject import component_text
from equip.schemas import Answer, AskRequest, Evidence

# A letter-first code with a number: PL-1001, E08, PX-310, PC200, PX-210B, SB-99, PX-7731-A,
# PD-1234567, ABCDE-123, ZX.90. "CAT 320" (capitals, one space, a number) is one too.
CODE_RE = re.compile(
    # PD-1234567, SB1234567, ZX.90, PX/1001, PX_1001 (any case, one separator)
    r"(?<![\w-])([A-Za-z]{1,6}[-./_=]?\d{1,12}(?:-[A-Za-z0-9]{1,6})*[A-Za-z]{0,2}"
    # PX 1001, PX:1001, PX#1001, PX (1001), E 99 (capitals, a space or a bracket in between)
    r"|(?:[A-Z]{2,6}|E)[\s:#(\[]{1,3}\d{2,12}(?:-[A-Za-z0-9]{1,6})*[A-Za-z]{0,2}"
    # P X 1001 (the letters apart)
    r"|[A-Z](?:[ -][A-Z]){1,5}[ -]\d{2,12}(?:-[A-Za-z0-9]{1,6})*[A-Za-z]{0,2})(?![\w])"
)
_NOT_A_CODE_RE = re.compile(
    r"(?:step|page|pages|fig|figure|table|item|items|section|chapter|line|row|ref|rev|revision|"
    r"version|level|stage|phase|grade|class|type|mode|option|tier|no|nr|serial|ser|sn|s|"
    r"model|part|parts|number|year|years|hours|hour)[ .-]?\d+",
    re.IGNORECASE,
)
_THREAD_RE = re.compile(r"m\d{1,2}", re.IGNORECASE)  # M10: a thread size, not a code
_SERIAL_TOKEN_RE = re.compile(r"(?:s ?n|ser|s)[- ]?\d+", re.IGNORECASE)
_MODEL_LIKE_RE = re.compile(r"[a-z]{2,3}\d{2,3}[a-z]?")
_BULLETIN_RE = re.compile(r"(?:sb|tsb|tb|sib|bul)\d+[a-z]?")
_BULLETIN_BEFORE_RE = re.compile(r"bulletins?\s*(?:no\.?|number|#)?\s*$", re.IGNORECASE)
_ID_TOKEN_RE = re.compile(r"[a-z]+\d+[a-z]*")

_GENERIC = frozenset(
    [
        "use", "used", "using", "reuse", "reused", "reusing", "apply", "applied", "applying",
        "need", "needed", "needs", "right", "wrong", "correct", "tell", "give", "show", "many",
        "much", "long", "any", "all", "other", "also", "just", "only", "same", "different",
        "per", "via", "tighten", "tightened", "tightening", "manual", "manuals",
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
    return re.sub(r"[^A-Za-z0-9]+", "", code).casefold()


# A code typed apart or in lower case: "PX / 1001", "px 1001", "e 99" are the codes PX-1001, E-99.
_APART_RE = re.compile(r"(?<![\w/-])([A-Z]{2,6}|E)[ \t\xa0]*[/:#_][ \t\xa0]*(?=\d)")
_LOWER_RE = re.compile(r"(?<![\w-])([A-Za-z]{2,3}|[Ee])[ \t\xa0]+(\d{2,12})(?![\w])")
_SHORT_WORDS = frozenset(
    re.findall(
        r"[a-z]+",
        "of to at is in on by up or as an no be it if do we he my us so and the for bar psi kpa nm ft lb "
        "lbs kg mm cm min max set per via not has can new old one two low off out top row was are but its "
        "our any all too use mph rpm gpm hrs day end yes got let may ref sec ton ten fix add see tab fig "
        "mpa hz kw rev rpm deg",
    )
)


# px:1001, Px (1001), px #1001: a short prefix in any case, a separator, a number. The prefix is
# a code only when it is not an English word (_SHORT_WORDS), so "no: 12" is left alone.
_SHORT_SEP_RE = re.compile(
    r"(?<![\w/-])([A-Za-z]{2,3}|[Ee])[ \t\xa0]*[:#(\[/_][ \t\xa0]*[:#(\[]?[ \t\xa0]*(\d{2,12})(?![\w])"
)
# The two letters apart in one case: p x 1001, S b 99 (not "a b 12" or "m x 12").
_LETTERS_APART_RE = re.compile(
    r"(?<![\w/-])([A-Za-z])[ \t\xa0.-]([A-Za-z])[ \t\xa0.-](\d{2,12})(?![\w])"
)
_NOT_APART = frozenset(["a", "i", "m", "x"])


def tidy_question(text: str) -> str:
    """The question with the codes typed apart or in lower case written as PX-1001."""
    text = _APART_RE.sub(lambda m: f"{m.group(1)}-", text)

    def short(m: re.Match[str]) -> str:
        if m.group(1).casefold() in _SHORT_WORDS:
            return m.group(0)
        return f"{m.group(1).upper()}-{m.group(2)}"

    def apart(m: re.Match[str]) -> str:
        if m.group(1).casefold() in _NOT_APART:
            return m.group(0)
        return f"{m.group(1).upper()}{m.group(2).upper()}-{m.group(3)}"

    text = _SHORT_SEP_RE.sub(short, text)
    text = _LETTERS_APART_RE.sub(apart, text)

    def upper(m: re.Match[str]) -> str:
        if m.group(1).casefold() in _SHORT_WORDS:
            return m.group(0)
        return f"{m.group(1).upper()}-{m.group(2)}"

    return _LOWER_RE.sub(upper, text)


def question_codes(request: AskRequest) -> list[str]:
    """The identifiers the question cites, in order, without the model of the request."""
    question = normalize_question(request.question)
    pattern = model_re([request.machine.model or ""]) if request.machine.model else None
    text = tidy_question(pattern.sub(" ", question) if pattern else question)
    out: list[str] = []
    for match in CODE_RE.finditer(text):
        token = match.group(1)
        if (
            _THREAD_RE.fullmatch(token)
            or _SERIAL_TOKEN_RE.fullmatch(token)
            or _NOT_A_CODE_RE.fullmatch(token)
        ):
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


@functools.lru_cache(maxsize=8)
def corpus_codes(model: str) -> frozenset[str]:
    """The codes written in the shipped corpus (data/) for this machine model: its manuals, the
    internal notes, its rows of the parts catalog and its field reports. Text only evidence
    carries just the sections the search returned, so a code that exists for the machine but was
    not returned must not be called missing there. A code of another model, or of no document,
    is still missing."""
    root = Path(__file__).resolve().parents[3] / "data"
    folder = re.sub(r"[^a-z0-9]", "", model.casefold())
    codes: set[str] = set()
    if not root.is_dir():
        return frozenset()
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix not in {".md", ".csv", ".json", ".jsonl", ".txt"}:
            continue
        rel = path.relative_to(root).parts
        if rel[0] == "manuals" and len(rel) > 2 and rel[1] not in {folder, "internal"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if rel[0] in {"parts", "field"}:
            text = "\n".join(ln for ln in text.splitlines() if model.casefold() in ln.casefold())
        elif rel[0] != "manuals":
            continue
        codes.update(compact(m) for m in CODE_RE.findall(text))
        if rel[0] == "manuals":
            codes.update(_ID_TOKEN_RE.findall(re.sub(r"[-_#./]", " ", path.as_posix().casefold())))
    return frozenset(codes)


# --- the closed world: a prefix of the catalog that is not this machine's, and a number that
# nothing explains. No list of spellings: whatever is written around them, they are read. -------


@functools.lru_cache(maxsize=1)
def catalog_prefixes() -> frozenset[str]:
    """The letters that start a part code of the catalog (PX, PL, PD): the machines' own."""
    out = {"PD", "PL", "PX"}
    path = Path(__file__).resolve().parents[3] / "data" / "parts" / "catalog.csv"
    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="ignore")
        out.update(m.group(1) for m in re.finditer(r"(?:part:|,|^)([A-Z]{2,3})-\d", text, re.MULTILINE))
    return frozenset(out)


# What follows a prefix before its number: separators, quotes, brackets, "no." and "number".
_TAIL_RE = re.compile(
    r"(?:[\s\"'\)\]\-_./\\|:#,=+*~(\[]|no\b\.?|nr\b\.?|num(?:ber)?\b)*"
    r"(\d[0-9A-Za-z]*(?:-[0-9A-Za-z]{1,6})*(?: \d[0-9A-Za-z]*(?:-[0-9A-Za-z]{1,6})*)*)?",
    re.IGNORECASE,
)


def _foreign_prefixes(request: AskRequest, original: Evidence, known: frozenset[str]) -> list[str]:
    """A prefix of the catalog that is not the machine's, written as a word in any case or with
    its letters apart (P X, p-x, P.X.). Allowed only when it begins a code that the original
    evidence holds (a documented replacement)."""
    own = re.match(r"[A-Za-z]+", request.machine.model or "")
    own_prefix = own.group(0).upper() if own else ""
    text = normalize_question(request.question)
    have = evidence_codes(original) | known
    out: list[str] = []
    for prefix in sorted(catalog_prefixes() - {own_prefix}):
        word = re.escape(prefix)
        apart = r"[ .\-]+".join(re.escape(c) for c in prefix)
        pattern = re.compile(rf"(?<![A-Za-z0-9])(?:{word}|{apart})(?![A-Za-z])\.?", re.IGNORECASE)
        for hit in pattern.finditer(text):
            tail = _TAIL_RE.match(text, hit.end())
            number = tail.group(1) if tail else None
            if number and compact(prefix + number) in have:
                continue
            token = f"{prefix}{number}" if number else prefix
            if token not in out:
                out.append(token)
    return out


_UNIT_AFTER = re.compile(
    r"\s*(?i:n[\u00b7.\s]?m|nm|kpa|mpa|pa|bar|psi|mm|cm|km|kg|lbf|lb|ft|hours?|hrs?|h|rpm|hz|min|"
    r"kw|ml|%|\u00b0\s?[cf])(?![A-Za-z])"
)
_LABEL_BEFORE = re.compile(
    r"(?:step|steps|page|pages|fig|figure|table|item|items|section|chapter|line|row|ref|rev|"
    r"revision|version|level|stage|phase|grade|class|type|mode|option|tier|year|years)\s*[.#:]?\s*$",
    re.IGNORECASE,
)
_SOURCE_NEAR = re.compile(
    r"manual|bulletin|catalog|handbook|guide|document|datasheet|brochure|edition|release|"
    r"revision|version|update|issued|published",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"(?:19|20)\d\d")
_YEAR_CUE = re.compile(r"(?:\b(?:in|since|from|year|of|during|dated|edition|model year)\s*)$", re.IGNORECASE)


def _evidence_digits(have: Iterable[str]) -> set[str]:
    out: set[str] = set()
    for code in have:
        out.update(re.findall(r"\d+", code))
    return out


def _digit_runs(text: str) -> list[tuple[str, int, int]]:
    """Every run of three or more digits: digits apart by one space count together when one of
    the groups is short ("1 0 0 1", "1 001"); groups of three or more are separate numbers."""
    out: list[tuple[str, int, int]] = []
    for run in re.finditer(r"(?<!\d)(?<!\d[.,])\d+(?: \d+)*(?!\d)(?![.,]\d)", text):
        groups = list(re.finditer(r"\d+", run.group()))
        if all(len(g.group()) >= 3 for g in groups):
            out.extend((g.group(), run.start() + g.start(), run.start() + g.end()) for g in groups)
        else:
            out.append((re.sub(r" ", "", run.group()), run.start(), run.end()))
    return [r for r in out if len(r[0]) >= 3]


def _unexplained_numbers(request: AskRequest, original: Evidence, known: frozenset[str]) -> list[str]:
    """Level 1, numbers. Every sequence of three or more digits must be explained: the serial
    of the request or the one the question writes, the model, a value with a unit, a year next
    to a source, a label (step 100), or the digits of a part, fault or bulletin of the original
    evidence. A number alone that is the number of a part of this machine is explained too."""
    text = normalize_question(request.question)
    known_digits = _evidence_digits(evidence_codes(original) | known)
    serials = {str(request.machine.serial)} if request.machine.serial is not None else set()
    for _, numbers in serial_constraints(text):
        serials.update(str(n) for n in numbers)
    serials.update(re.findall(r"\d+", request.machine.model or ""))
    out: list[str] = []
    for digits, start, end in _digit_runs(text):
        if digits in serials or digits in known_digits:
            continue
        if _UNIT_AFTER.match(text, end) or _LABEL_BEFORE.search(text[:start]):
            continue
        if _YEAR_RE.fullmatch(digits) and (
            _SOURCE_NEAR.search(text[max(0, start - 40) : end + 40])
            or _YEAR_CUE.search(text[:start])
            or (text[start - 1 : start] == "(" and text[end : end + 1] == ")")
        ):
            continue
        if digits not in out:
            out.append(digits)
    return out


def missing_codes(request: AskRequest, original: Evidence) -> list[str]:
    """The codes of the question that the original evidence does not hold, a prefix of another
    machine, and a number that nothing explains."""
    have = evidence_codes(original)
    text_only = not original.paths and not original.facts
    known = corpus_codes(request.machine.model) if text_only else frozenset()
    out = [c for c in question_codes(request) if compact(c) not in have and compact(c) not in known]
    for extra in (
        *_foreign_prefixes(request, original, known),
        *_unexplained_numbers(request, original, known),
    ):
        if not any(compact(extra) == compact(c) or compact(extra) in compact(c) for c in out):
            out.append(extra)
    return out


def _looks_like_model(token: str, question: str) -> bool:
    flat = compact(token)
    if _BULLETIN_RE.fullmatch(flat):
        return False
    before = question[: question.casefold().find(token.casefold())]
    if _BULLETIN_BEFORE_RE.search(before):
        return False
    return _MODEL_LIKE_RE.fullmatch(flat) is not None


def identifier_decision(request: AskRequest, original: Evidence) -> Decision | None:
    """Level 1. A refusal when a code of the question is not in the original evidence, in
    every retrieval mode (text only evidence has the codes of its sections)."""
    missing = missing_codes(request, original)
    if not missing:
        return None
    question = normalize_question(request.question)
    if any(_looks_like_model(c, question) for c in missing):
        return Decision("missing_model", detail="the question names a model without evidence")
    return Decision("no_evidence", detail="the question cites a code without evidence")


def _stems(text: str) -> set[str]:
    return {_stem(w) for w in _WORD_RE.findall(text.casefold())}


# The quantity a value question asks for, and the nouns it asks for a thing of.
_QUANTITY = frozenset(["torque", "pressure", "tension", "clearance", "capacity", "force", "flow"])
_THING = frozenset(["part", "parts", "kit", "kits", "number", "value", "spec", "specification"])
_DETERMINER = frozenset(["the", "a", "an", "this", "that", "my", "our", "your", "its", "these", "those"])
_OBJECT_PREPOSITION = frozenset(["for", "on", "of", "in", "at", "from", "about", "inside", "under"])
_OBJECT_VERB = frozenset(["replaces", "replace", "replacing", "fits", "fit"])
# A fluid or a system is not the component that a torque or a pressure belongs to.
_FLUID = frozenset(["oil", "hydraulic", "fluid", "fuel", "coolant", "water", "air", "grease"])
_SOURCE_PHRASE = re.compile(
    r"\b(?:in|from|per|according to|on)\s+(?:the\s+|a\s+|an\s+)?"
    r"((?:[a-z0-9]+\s+){0,2}?(?:manual|manuals|bulletin|bulletins|handbook|catalog|catalogue|guide|"
    r"document|datasheet|brochure))\b"
)
_TOKEN_RE = re.compile(r"[a-z]+|(?<!\d)(?:19|20)\d\d(?!\d)|[,.;:?!()]|#")


def _skipped() -> set[str]:
    return {_stem(w) for w in _STOP | _KIND_OF_ANSWER | _GENERIC | _FLUID}


def _asked_words(request: AskRequest) -> list[str]:
    """The words that name what the question asks about: the words just before the quantity
    ("cab bolt torque"), the object after it ("torque for the swing motor", "which part
    replaces cab") and the source ("in the 2019 manual"). Machine, serial and codes are out."""
    question = tidy_question(normalize_question(request.question))
    subject, _ = _without_safe_state(question, request.machine.model or "")
    wanted, _ = _split_negated(component_text(_lookup_text(subject), request.machine.model or ""))
    plain = CODE_RE.sub(" # ", wanted).casefold()
    plain = _without_machine(plain, [request.machine.model or ""])
    skip = _skipped()
    tokens = _TOKEN_RE.findall(NATIVE_UNIT.sub("#", plain))

    def content(word: str) -> bool:
        return (len(word) >= 3 or word.isdigit()) and word.isalnum() and _stem(word) not in skip

    out: list[str] = []

    def take(word: str) -> None:
        stem = _stem(word)
        if stem not in out:
            out.append(stem)

    for i, word in enumerate(tokens):
        if word in _QUANTITY:
            j = i - 1
            before: list[str] = []
            while j >= 0 and len(before) < 3 and content(tokens[j]):
                before.insert(0, tokens[j])
                j -= 1
            for w in before:
                take(w)
        introducer = (
            word in _OBJECT_PREPOSITION
            and i > 0
            and (tokens[i - 1] in _QUANTITY or tokens[i - 1] in _THING)
        ) or (
            word in _OBJECT_VERB
            and i > 0
            and (tokens[i - 1] in _THING or tokens[i - 1] in {"which", "what"})
        )
        if introducer:
            j = i + 1
            while j < len(tokens) and tokens[j] in _DETERMINER:
                j += 1
            n = 0
            while j < len(tokens) and n < 3 and content(tokens[j]):
                take(tokens[j])
                j += 1
                n += 1
    bare = re.sub(r"\s+", " ", CODE_RE.sub(" ", wanted).casefold())
    if tokens and tokens[0] in _OBJECT_PREPOSITION | {"with", "regarding"}:
        # "For the cab, what is the case bolt torque?": the thing the whole question is about
        j = 1
        lead: list[str] = []
        while j < len(tokens) and tokens[j] in _DETERMINER:
            j += 1
        while j < len(tokens) and len(lead) < 3 and content(tokens[j]):
            lead.append(tokens[j])
            j += 1
        if j < len(tokens) and tokens[j] == ",":
            for w in lead:
                take(w)
    for i, word in enumerate(tokens):
        if word in _CONDITION:  # "if I reuse old bolts": what the answer must hold true for
            j, n = i + 1, 0
            while j < len(tokens) and n < 4 and tokens[j] not in ",.;:?!()":
                if content(tokens[j]):
                    take(tokens[j])
                    n += 1
                j += 1
    for match in _SOURCE_PHRASE.finditer(bare):
        for word in _TOKEN_RE.findall(match.group(1)):
            if word.isalnum() and (len(word) >= 3 or word.isdigit()):
                take(word)
    # "for bulletin", "for handbook": a source named where a component belongs.
    for i, word in enumerate(tokens):
        if word in _SOURCES and i > 0 and tokens[i - 1] in _OBJECT_PREPOSITION | _OBJECT_VERB:
            take(word)
    return out


_CONDITION = frozenset(["if", "unless"])
_SOURCES = frozenset(
    ["manual", "bulletin", "handbook", "catalog", "catalogue", "guide", "document", "datasheet"]
)


def _document_words(section_id: str) -> set[str]:
    """The words of the name of the document ("service-manual-pd90-systems"), not of the
    section: the name says which source it is."""
    return _stems(re.sub(r"[-_.]", " ", section_id.split("#", 1)[0]))


def _node_words(answer: Answer) -> set[str]:
    """The words of the nodes on the paths the answer shows: the symptom and the fault the
    question can name ("slow-swing"), the procedure and the specification it asks for
    ("torque-case-bolts"), the tool, and the documents they come from ("service-manual-px210").
    A cause or a component on the path is not named by the question, so it covers nothing
    ("worn-bucket-pins", "swing-motor"). The paths are checked against the evidence."""
    words: set[str] = set()
    for st in steps(answer.paths):
        for node in (st.src, st.dst):
            if not node.startswith(("cause:", "component:", "safety:", "part:")):
                words |= _stems(re.sub(r"[-_:.]", " ", node))
        words |= _document_words(st.section_id or "")
    return words


def _haystack(answer: Answer, original: Evidence) -> set[str]:
    """What the evidence says about the answer: the cited sections and the names of their
    documents, the quotes, and the nodes of the paths. The words of the answer text itself are
    not in it: a word added to the text must not make itself covered."""
    words: set[str] = set()
    cited = {c.section_id for c in answer.citations}
    for sec in original.sections:
        if sec.section_id in cited:
            words |= _stems(f"{sec.heading} {sec.body}")
    for cite in answer.citations:
        words |= _stems(cite.quote)
        words |= _document_words(cite.section_id)
    return words | _node_words(answer)


def _covered(word: str, have: set[str]) -> bool:
    """The word is in the text, or a form of it is (bleed, bleeding: 5 letters or more and at
    most 3 more). "case" is not in "casework"."""
    if word in have:
        return True
    return len(word) >= 5 and any(
        len(h) >= 5
        and abs(len(h) - len(word)) <= 3
        and (h.startswith(word) or word.startswith(h))
        for h in have
    )


def unmatched_words(request: AskRequest, answer: Answer, original: Evidence) -> list[str]:
    """Level 2. The words that name what the question asks about and that the answer does not
    cover."""
    have = _haystack(answer, original)
    asked = _asked_words(request)
    missing = [word for word in asked if not _covered(word, have)]
    if not missing:
        return []

    # A spelling repair needs an exact, independent subject word from the same
    # cited specification. Never use scattered words from the entire manual.
    spec_sections = {s.section_id for s in steps(answer.paths) if s.rel == "HAS_SPEC"}
    cited = {c.section_id for c in answer.citations} & spec_sections
    labels = [label_terms(sec.heading) for sec in original.sections if sec.section_id in cited]
    exact = set(asked) - set(missing)
    missing = [
        word for word in missing
        if not any(exact & label and len(transpositions(word) & label) == 1 for label in labels)
    ]
    # "swing motor" is one part. The line for swing already names it.
    missing = [
        word
        for word in missing
        if word != "motor"
        or not any(
            re.search(rf"\b{re.escape(other)}\s+motors?\b", request.question, re.IGNORECASE)
            for other in missing
            if other != "motor"
        )
    ]
    return missing[:MAX_WORDS]


def warning_lines(words: Iterable[str]) -> list[str]:
    return [f'The cited sections do not mention "{w}".' for w in words]


def warned_words(answer: Answer) -> set[str]:
    return set(_WARNING_RE.findall(answer.text))


def without_warnings(text: str) -> str:
    """The text without the lines that quote a word of the question (a year is not a value)."""
    return _WARNING_RE.sub("", text)
