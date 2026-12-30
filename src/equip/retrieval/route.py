import re

from equip.retrieval.normalize import words
from equip.retrieval.spec_terms import NATIVE_UNIT, VALUE_WORD
from equip.schemas import Route

# Keep compounds intact: the tokenizer separates the two letters of N·m.
SPEC_UNIT = re.compile(
    r"\b(?:newton[ -]+met(?:re|er)s?|n[·. -]?m|ft[ -]?lbf?|lbf?[ -]?ft|kpa|mpa|psi|bar)\b",
    re.IGNORECASE,
)


_LOCKOUT = re.compile(r"\block(?:s|ed|ing)?[\s-]?out\b", re.IGNORECASE)
_REASON = re.compile(
    r"\b(?:why|reasons?|rationale|purpose|hazards?|dangers?|risks?|prevent(?:s|ed)?|"
    r"protect(?:s|ed)?|address(?:es)?)\b",
    re.IGNORECASE,
)
# A request for the lockout procedure itself, which the corpus does not hold.
_LOCKOUT_PROCEDURE = re.compile(
    r"\b(?:lock[\s-]?out\s+(?:procedures?|steps?|instructions?)|"
    r"(?:procedures?|steps?|instructions?)\s+(?:for|to|of|on)\s+(?:the\s+|a\s+|how\s+to\s+)?(?:hydraulic\s+)?lock|"
    r"how\s+(?:do|to|can|should|would)|perform|carry\s+out|release|relieve)\b",
    re.IGNORECASE,
)


def asks_lockout_reason(question: str) -> bool:
    """The question asks why a lockout is required, and not how to apply one."""
    return bool(
        _LOCKOUT.search(question)
        and _REASON.search(question)
        and not _LOCKOUT_PROCEDURE.search(question)
    )


def route(question: str, kinds: set[str]) -> Route:
    tokens = set(words(question))
    if asks_lockout_reason(question):
        return "diagnose"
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
