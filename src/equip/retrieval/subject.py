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
        "tight", "tighten", "tightened", "tightening", "torque", "torqued", "spec",
        "reusing", "reuse", "holding", "securing", "attaching", "mounting", "called",
        "old", "new", "original", "extra", "loose", "bent", "replacement", "current",
        "it", "they", "them", "has", "have", "does", "there", "take",
    }
)
_POST = re.compile(
    r"^(?:\s+(?:torque|tightening\s+torque))?(?:\s+(?:is\s+)?(?:listed|specified|required))?"
    r"\s+(?:on|of|for|holding|securing|attaching|in)\s+(?:(?:the|a|an|my|our)\s+)?",
    re.I,
)
_REFERENCE = re.compile(r"\b(?:concerns|regarding|about|working on)\s+(?:the\s+)?([^.!?;]+)[.!?;]", re.I)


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
        if match := _POST.match(tail):
            words = _noun(re.findall(r"[a-z]+|[^\w\s]", tail[match.end():]))
            if words:
                owners.append(words)
        if i and tokens[i - 1][0] == "its":
            for subject in _REFERENCE.finditer(text[:token.start()]):
                words = _noun(subject[1].split())
                if words:
                    owners.append(words)
    return owners
