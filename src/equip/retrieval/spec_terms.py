"""Lexical matching of equipment labels. Numbers and identifiers never receive fuzzy matches."""

import re
from collections.abc import Iterable

# Keep the symbol and the spelled-out native unit equivalent during search.
NATIVE_UNIT = re.compile(r"\b(kilopascals?|kpa|newton[ -]+met(?:re|er)s?|n[·. -]?m)\b", re.I)
VALUE_WORD = re.compile(
    r"\b(?:torqu(?:e[ds]?|ing)|tight(?:ly|en(?:s|ed|ing)?)?|pressures?|"
    r"spec(?:s|ifications?)?)\b",
    re.I,
)
_NON_SUBJECT = frozenset(
    "a an the of on for in to by from before after and with at model serial series "
    "late early from service systems manual bulletin current rev revision".split()
)


def form(word: str) -> str:
    if word == "disk":
        return "disc"
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def label_terms(text: str) -> set[str]:
    """Subject words from a graph label, excluding quantity, unit, model and serial."""
    text = VALUE_WORD.sub(" ", NATIVE_UNIT.sub(" ", text))
    tokens = re.findall(r"[a-z0-9]+", text.casefold())
    return {form(w) for w in tokens if w.isalpha() and len(w) > 1 and w not in _NON_SUBJECT}


def match_terms(query: Iterable[str], label: set[str]) -> set[str]:
    """Return matched label words, counting each once. A typo needs an independent exact word."""
    words = {form(w) for w in query}
    exact = words & label
    if not exact:
        return set()
    matched = set(exact)
    for word in words - label:
        if not word.isalpha():
            continue
        # Inflections retain their lexical base, e.g. tension / tensioning.
        if word.endswith("ing") and len(word) >= 7 and word[:-3] in label:
            matched.add(word[:-3])
        if len(word) < 5:
            continue
        for index in range(len(word) - 1):
            variant = word[:index] + word[index : index + 2][::-1] + word[index + 2 :]
            if variant in label:
                matched.add(variant)
    return matched
