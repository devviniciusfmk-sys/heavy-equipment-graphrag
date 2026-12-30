import re

from equip.retrieval.normalize import words
from equip.retrieval.spec_terms import NATIVE_UNIT, VALUE_WORD
from equip.schemas import Route

# Keep compounds intact: the tokenizer separates the two letters of N·m.
SPEC_UNIT = re.compile(
    r"\b(?:newton[ -]+met(?:re|er)s?|n[·. -]?m|ft[ -]?lbf?|lbf?[ -]?ft|kpa|mpa|psi|bar)\b",
    re.IGNORECASE,
)


def route(question: str, kinds: set[str]) -> Route:
    tokens = set(words(question))
    if tokens & {"part", "parts", "superseded", "supersedes", "replacement"} or "part" in kinds:
        return "parts"
    # Track tension names a specification. Other questions still fall through to lookup.
    if (
        SPEC_UNIT.search(question)
        or NATIVE_UNIT.search(question)
        or VALUE_WORD.search(question)
        or {"track", "tension"} <= tokens
        or {"lock", "out"} <= tokens
        or kinds & {"fault_code", "cause", "symptom", "procedure"}
        or tokens
        & {
            "fault",
            "why",
            "diagnose",
            "repair",
            "torque",
            "tight",
            "tighten",
            "pressure",
            "bent",
            "tool",
            "safety",
            "lockout",
        }
    ):
        return "diagnose"
    return "lookup"
