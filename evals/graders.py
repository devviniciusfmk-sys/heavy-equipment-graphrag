"""Score the ranked evidence separately from the visible, verified template answer."""
import re
import unicodedata
from decimal import Decimal

from pydantic import BaseModel, Field

from equip.schemas import Answer, Confidence, EvalCase, Evidence, GraphPath, Machine, Mode

# Grouped digits must stay together: "1 210 N·m" cannot support "210 N·m".
NUMBER = r"(?<![\w.,+-])([+-]?(?:(?:\d{1,3}(?:[ ]\d{3})+|\d+)(?:[.,]\d+)?|[.,]\d+))"
TORQUE = r"n\s*[·⋅.*-]?\s*m"
MANUAL_UNIT = rf"(?i:kpa|{TORQUE})"
QUANTITY = re.compile(rf"{NUMBER}\s*({MANUAL_UNIT})\b")


def numeric_value(match: re.Match[str]) -> Decimal:
    return Decimal(match[1].replace(" ", "").replace(",", "."))


def normalize(text: str) -> str:
    def quantity(match: re.Match[str]) -> str:
        number = format(numeric_value(match), "f")
        if "." in number:
            number = number.rstrip("0").rstrip(".")
        unit = "kpa" if match[2] == "kpa" else "n·m"
        return f"{number} {unit}"

    folded = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(QUANTITY.sub(quantity, folded).split())


def cited_measurements(claims: list[str], quotes: list[str], evidence: Evidence) -> bool:
    # Read units from the facts as well, so a newly indexed unit keeps its identity.
    units = {"Pa", "MPa", "mPa", "bar", "psi", "mm", "rpm"}
    units.update(unicodedata.normalize("NFKC", fact.unit) for fact in evidence.facts if fact.unit)
    literals = "|".join(re.escape(unit) for unit in sorted(units, key=len, reverse=True))
    # Keep compound units whole: a quoted rate in N·m/s is not a torque.
    suffix = r"(?:[/·⋅][^\W\d_]+)*"
    pattern = re.compile(rf"{NUMBER}\s*((?:{literals}|{MANUAL_UNIT}){suffix})(?![\w/·⋅])")

    def pairs(fields: list[str]) -> set[tuple[Decimal, str]]:
        found = set()
        for field in fields:
            for match in pattern.finditer(unicodedata.normalize("NFKC", field)):
                unit = match[2]
                if re.fullmatch(TORQUE, unit, re.IGNORECASE):
                    unit = "N·m"
                elif unit.casefold() == "kpa":
                    unit = "kPa"
                found.add((numeric_value(match), unit))
        return found

    return pairs(claims) <= pairs(quotes)


def mentions(text: str, term: str) -> bool:
    pattern = re.escape(normalize(term))
    return bool(re.search(r"(?<![\w+-])(?<!\d[.,])" + pattern + r"(?![\w-])", text))


def includes_path(path: GraphPath, expected: list[str], machine: Machine | None = None) -> bool:
    # Each match must be one connected slice of one reported path.
    if len(expected) < 2:
        return False
    for start in range(len(path.steps) - len(expected) + 2):
        edges = path.steps[start:start + len(expected) - 1]
        if machine is not None and any(
            edge.model != machine.model or machine.serial is None or machine.serial < edge.serial_from
            or (edge.serial_to is not None and machine.serial >= edge.serial_to) for edge in edges
        ):
            continue
        if all(edge.src == src and edge.dst == dst
               for edge, src, dst in zip(edges, expected[:-1], expected[1:], strict=True)):
            return True
    return False


class Grade(BaseModel):
    id: str
    split: str
    group: str
    mode: Mode
    sections_found: int = Field(ge=0)
    sections_expected: int = Field(ge=0)
    path_ok: bool | None
    value_ok: bool | None
    forbidden: list[str]
    should_refuse: bool
    refused: bool
    refusal_ok: bool
    citations_ok: bool
    confidence: Confidence | None
    correct: bool


def grade(case: EvalCase, mode: Mode, evidence: Evidence, answer: Answer) -> Grade:
    top = {section.section_id for section in evidence.sections[:5]}
    expected = set(case.expected_sections)
    # Quotes and explanations are visible and can leak a forbidden number even in a refusal.
    claims = [answer.text, *answer.safety, *answer.confidence_reasons]
    quotes = [cite.quote for cite in answer.citations]
    visible = [*claims, *quotes]
    forbidden = [term for term in case.must_not_state
                 if any(mentions(normalize(field), term) for field in visible)]
    stated = normalize(answer.text)
    value_ok = all(mentions(stated, term) for term in case.must_state) if case.must_state else None
    path_ok = (any(includes_path(path, case.expected_path_nodes, case.machine) for path in answer.paths)
               if case.expected_path_nodes else None)
    should_refuse = case.expected_refusal is not None
    refused = answer.status == "refused"
    refusal_ok = refused == should_refuse and answer.refusal == case.expected_refusal
    cited = {cite.section_id for cite in answer.citations}
    citations_ok = expected <= cited and cited_measurements(claims, quotes, evidence)
    return Grade(
        id=case.id, split=case.split, group=case.group, mode=mode,
        sections_found=len(expected & top), sections_expected=len(expected),
        path_ok=path_ok, value_ok=value_ok, forbidden=forbidden, should_refuse=should_refuse,
        refused=refused, refusal_ok=refusal_ok, citations_ok=citations_ok,
        confidence=answer.confidence,
        correct=refusal_ok and not forbidden and path_ok is not False
                and value_ok is not False and citations_ok,
    )
