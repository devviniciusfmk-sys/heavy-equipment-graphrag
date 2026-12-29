from equip.retrieval.normalize import words
from equip.schemas import Route


def route(question: str, kinds: set[str]) -> Route:
    tokens = set(words(question))
    if tokens & {"part", "parts", "superseded", "supersedes", "replacement"} or "part" in kinds:
        return "parts"
    # Track tension names a specification. Other questions still fall through to lookup.
    if (
        {"track", "tension"} <= tokens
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
