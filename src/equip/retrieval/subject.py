"""Read the owner of a fastener without confusing the fastener with the component."""

import re

from equip.retrieval.spec_terms import NATIVE_UNIT, VALUE_WORD, form

_FASTENER = {"bolt", "screw", "fastener", "nut", "stud"}
# These words delimit a component noun phrase. A physical modifier (e.g.
# "filter guard" or "sensor bracket") remains part of its identity.
_BOUNDARY = frozenset(
    {
        "a", "an", "the", "this", "that", "its", "my", "our", "what", "which", "how",
        "for", "of", "on", "to", "at", "per", "in", "from", "with", "before", "after",
        "without", "if", "or", "and", "but", "by", "is", "are", "was", "be", "do",
        "can", "could", "would", "should", "must", "i", "we", "you", "me", "please",
        "give", "check", "confirm", "use", "need", "require", "apply", "applies",
        "value", "setting", "specified", "listed", "serial", "s", "n", "size",
        "pressure", "tight", "tighten", "tightened", "tightening", "torque", "torqued", "spec",
        "reusing", "reuse", "holding", "securing", "attaching", "mounting", "called",
        "quote", "quotation", "estimate", "worksheet", "budget", "manual", "model",
        "unit", "units", "number", "machine", "tractor", "loader", "excavator", "paperwork",
        "nm", "kpa", "bolt", "bolts", "specification", "figure", "as",
        "early", "late", "series", "lock", "locking", "step", "page", "part", "old", "new", "original", "extra", "loose", "bent", "replacement", "current",
        "it", "they", "them", "has", "have", "does", "there", "take",
    }
)
_POST = re.compile(
    r"^(?:\s+(?:torque|tightening\s+torque))?(?:\s+(?:is\s+)?(?:listed|specified|required))?"
    r"\s+(?:on|of|for|holding|securing|attaching|in)\s+(?:(?:the|a|an|my|our)\s+)?",
    re.IGNORECASE,
)
_REFERENCE = re.compile(r"\b(?:concerns|regarding|about|working on)\s+(?:the\s+)?([^.!?;]+)[.!?;]", re.IGNORECASE)


# Remove a complete administrative clause only. Words between the document
# name and the lookup may describe a component, a condition, or a source.
_DOCUMENT = (
    r"(?:(?:job|repair|service|shop|customer|cost|parts|written)\s+)?"
    r"(?:work[ -]orders?|service[ -]orders?|job[ -]cards?|quotes?|quotations?|"
    r"estimates?|worksheets?|budgets?|paperwork|service sheets?)"
)
_ARTICLE = r"(?:(?:an?|the|this|my|our|their)\s+)?"
_ADMIN = (
    rf"(?:(?:for|on)\s+{_ARTICLE}{_DOCUMENT}|"
    rf"(?:i(?:'m| am)|we(?:'re| are))\s+"
    rf"(?:preparing|writing(?: up)?|filling (?:in|out)|completing|reviewing|pricing|drafting)\s+"
    rf"{_ARTICLE}(?:{_DOCUMENT}|job|repair)|"
    rf"(?:i|we)\s+(?:have|need)\s+{_ARTICLE}{_DOCUMENT}(?:\s+ready)?)"
)
_ADMIN_PREFIX = re.compile(rf"^\s*{_ADMIN}\s*[,;:.!?–—-]\s*", re.IGNORECASE)
_ADMIN_TAIL = re.compile(
    rf"\s+(?:for\s+{_ARTICLE}{_DOCUMENT}|to (?:prepare|complete)\s+{_ARTICLE}{_DOCUMENT})"
    r"(?=\s*[?.!]?\s*$)", re.IGNORECASE,
)


def lookup_clause(question: str) -> str:
    """Identify the technical clause for matching. Safety checks use the full request."""
    if not (VALUE_WORD.search(question) or NATIVE_UNIT.search(question)):
        return question
    return _ADMIN_TAIL.sub("", _ADMIN_PREFIX.sub("", question))


_LIFT_ARM_PIN = re.compile(
    r"\blift[ -]arm (pins?)\b|\b(pins?) (?:on|of) (?:the )?lift[ -]arm\b", re.IGNORECASE
)


def component_text(question: str, model: str) -> str:
    """The PL-150 manual calls the lift arm pin the arm pin at both serial ranges."""
    if model.upper() == "PL-150":
        return _LIFT_ARM_PIN.sub(lambda m: "arm " + (m[1] or m[2]), question)
    return question


_PIN_REQUEST = re.compile(
    r"(?:^|[.!?,;:]\s*)\s*(?:please\s+)?(?:(?:what|which)\s+(?:is\s+)?)?(?:the\s+)?"
    r"(?:"
    r"(?:torque|pressure)(?:\s+(?:is|should be))?(?:\s+(?:listed|specified|required|used))?"
    r"\s+(?:for|of|on)\s+(?:the\s+)?(?P<after>[a-z][a-z -]*?)"
    r"|(?P<before>[a-z][a-z -]*?)\s+(?:torque|pressure)"
    r")\s*[?.!]?\s*$", re.IGNORECASE,
)
_PIN_LINK = re.compile(r"\s+(?:on|of|for)\s+(?:the\s+)?", re.IGNORECASE)


def requested_pin(question: str, model: str) -> set[str]:
    """Keep both the pin and its owner, including physical modifiers on either."""
    text = component_text(lookup_clause(question), model)
    match = _PIN_REQUEST.search(text)
    if not match:
        return set()
    noun = match["after"] or match["before"]
    words = {form(token) for token in _PIN_LINK.sub(" ", noun.lower()).replace("-", " ").split()}
    if "pin" not in words or any(word in _BOUNDARY and word != "bolt" for word in words):
        return set()
    return words


def _noun(tokens: list[str]) -> set[str]:
    result = set()
    for token in tokens:
        if not token.isalpha() or token in _BOUNDARY:
            break
        result.add(form(token))
    return result


def fastener_owners(question: str) -> list[set[str]]:
    """Each named owner must be supported by a single scoped label or section."""
    if not (VALUE_WORD.search(question) or NATIVE_UNIT.search(question)):
        return []
    text = re.sub(r"['’]s\b", "", question.casefold())
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)
    tokens = list(re.finditer(r"[a-z]+\d+|[a-z]+|\d+|[^\w\s]", text))
    owners = []
    for i, token in enumerate(tokens):
        if form(token[0]) not in _FASTENER:
            continue
        left = _noun([m[0] for m in reversed(tokens[:i])])
        if left:
            owners.append(left)
        tail = text[token.end():]
        if not left and (match := _POST.match(tail)):
            words = _noun(re.findall(r"[a-z]+|[^\w\s]", tail[match.end():]))
            if words:
                owners.append(words)
        if i and tokens[i - 1][0] == "its":
            for subject in _REFERENCE.finditer(text[:token.start()]):
                words = _noun(subject[1].split())
                if words:
                    owners.append(words)
    return owners


def quantity_subjects(question: str) -> list[set[str]]:
    """Capture an explicit noun phrase immediately adjoining a measured quantity."""
    tokens = re.findall(r"[a-z]+\d+|[a-z]+|\d+|[^\w\s]", question.casefold())
    subjects = []
    for i, word in enumerate(tokens):
        if word not in {"torque", "pressure"}:
            continue
        # A bolt can be the noun of a specification even though it cannot
        # identify its own owner. Keep it in the direct subject.
        end = i
        while end and tokens[end - 1] in {"bolt", "bolts"}:
            end -= 1
        noun = _noun(list(reversed(tokens[:end])))
        if end < i:
            noun.add("bolt")
        if noun:
            subjects.append(noun)
    return subjects


_DIRECT_SPEC = re.compile(
    r"^\s*(?:(?:what|which)\s+(?:is\s+)?(?:the\s+)?)?"
    r"(?:(?P<before>[\w -]+?)\s+(?:torque|pressure)|"
    r"(?:torque|pressure)\s+(?:goes\s+)?(?:for|of|on)\s+(?:the\s+)?(?P<after>[\w -]+)|"
    r"for\s+(?:the\s+)?(?P<lead>[\w -]+),\s*(?:what|which)\s+(?:torque|pressure))"
    r"\s*[?.!]?\s*$",
    re.IGNORECASE,
)


def direct_subject(question: str) -> set[str]:
    """Complete noun phrase in a standalone direct value question, when unambiguous."""
    match = _DIRECT_SPEC.fullmatch(question)
    if not match:
        return set()
    noun = next(group for group in match.groups() if group)
    words = re.sub(r"\s+of\s+(?:the\s+)?", " ", noun.casefold()).replace("-", " ").split()
    if any(not w.isalpha() or (w in _BOUNDARY and form(w) != "bolt") for w in words):
        return set()
    # Every circuit here is hydraulic: the word alone does not name a variant.
    return {form(w) for w in words if w != "hydraulic" or len(words) < 2}
