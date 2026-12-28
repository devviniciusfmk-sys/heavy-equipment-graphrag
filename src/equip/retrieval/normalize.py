"""Normalize words, identifiers and source aliases without a language model."""

import re

STOP = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "of",
    "to",
    "on",
    "do",
    "does",
    "my",
    "what",
    "how",
    "for",
    "in",
    "i",
    "it",
    "and",
    "list",
    "manual",
    "says",
    "please",
}


def words(text: str) -> tuple[str, ...]:
    return tuple(w for w in re.findall(r"[a-z0-9]+", text.casefold()) if w not in STOP)


def matches(question: str, labels: tuple[str, ...]) -> bool:
    question_words = words(question)
    packed = "".join(question_words)
    for label in labels:
        parts = words(label)
        if not parts:
            continue
        size = len(parts)
        if any(question_words[i : i + size] == parts for i in range(len(question_words))):
            return True
        if any(c.isdigit() for c in label) and "".join(parts) in packed:
            # Match the entire identifier, including digits and revision suffixes.
            pattern = r"[\W_]*".join(map(re.escape, parts))
            if re.search(r"(?<!\w)" + pattern + r"(?!\w)", question.casefold()):
                return True
    return False
