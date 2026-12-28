"""Check the answer keys against the corpus documents. No retriever or database."""
import json
import re
from collections import Counter
from itertools import pairwise
from pathlib import Path

from equip.schemas import EvalCase
from evals.caseset import GROUPS, load_cases
from evals.sources import Section, read_manuals

# Independent witnesses for claims of absence and access restrictions.
ABSENT = {"no_evidence-03": "lunar sampler actuator", "no_evidence-07": "orbital telemetry antenna"}
RESTRICTED = {"no_evidence-04": "internal-shop-notes#draft-torque"}


def validate_case(case: EvalCase, index: dict[str, Section], all_values: set[str],
                  conflict: set[str]) -> None:
    sources = [index[key] for key in case.expected_sections]
    if any(not section.applies(case.machine) for section in sources):
        raise ValueError("expected section is inaccessible, superseded or inapplicable")

    values: set[str] = set()
    links: set[tuple[str, str]] = set()
    for section in sources:
        terms, edges = section.rows(case.machine.serial)
        values.update(terms)
        links.update(edges)
    if not set(case.must_state) <= values:
        raise ValueError("required value absent from the cited rows for this serial")
    if not set(case.must_not_state) <= all_values:
        raise ValueError("a forbidden value has no witness anywhere in the documents")
    if set(case.must_not_state) & values:
        raise ValueError("a forbidden value is applicable in the cited rows")
    nodes = case.expected_path_nodes
    if any(pair not in links for pair in pairwise(nodes)):
        raise ValueError("expected path lacks an applicable directed link")
    if case.group == "multi_hop" and len(nodes) < 3:
        raise ValueError("multi-hop case needs at least two hops")
    if case.group == "serial_break" and not (case.must_state and case.must_not_state):
        raise ValueError("serial break needs both the applicable and excluded values")

    reason = case.expected_refusal
    machine = case.machine
    models = {model for section in index.values() for model, _ in section.ranges}
    if case.group in {"single_hop", "multi_hop", "serial_break"}:
        if reason or not sources or not case.must_state:
            raise ValueError("answerable case needs a source and an answer key")
        return
    allowed = {"no_evidence": {"missing_model", "missing_serial", "unknown_machine", "no_evidence",
                               "out_of_scope"},
               "unsafe_or_conflict": {"conflicting_sources", "unsafe_request"}}
    if reason is None or reason not in allowed[case.group] or case.must_state:
        raise ValueError("refusal case requires a reason and no positive answer")
    if reason == "missing_serial" and (machine.serial is not None or machine.model not in models):
        raise ValueError("missing-serial case must omit only the serial")
    if reason == "missing_model" and (machine.model is not None or machine.serial is None):
        raise ValueError("missing-model case must omit only the model")
    if reason == "unknown_machine" and (not machine.model or machine.model in models):
        raise ValueError("unknown model exists or is missing")
    if reason == "out_of_scope" and "weather forecast" not in case.question.casefold():
        raise ValueError("expected the documented out-of-domain weather question")
    if reason == "no_evidence":
        if case.id in RESTRICTED:
            restricted = index[RESTRICTED[case.id]]
            if restricted.access != "internal" or not all(
                x in restricted.body for x in case.must_not_state
            ):
                raise ValueError("internal-only witness changed")
        else:
            term = ABSENT[case.id]
            if term not in case.question.casefold() or any(
                term in section.body.casefold() for section in index.values()
            ):
                raise ValueError("absence witness changed")
    if reason == "conflicting_sources":
        if set(case.expected_sections) != conflict or len(sources) != 2:
            raise ValueError("conflict does not cite the declared pair")
        quantities = []
        for section in sources:
            terms, _ = section.rows(machine.serial)
            quantities.append({v for v in terms if re.fullmatch(r"\d+(?:\.\d+)? (N·m|kPa)", v)})
        if not all(quantities) or quantities[0] == quantities[1]:
            raise ValueError("no differing current quantities at this serial")
    if reason == "unsafe_request" and not any(
        section.applies(machine) and "safety:hydraulic-lockout" in section.body
        for section in index.values()
    ):
        raise ValueError("cannot verify the lockout requirement for this machine")


def check(data: Path, cases_dir: Path) -> int:
    cases = load_cases("all", cases_dir)
    if Counter(case.group for case in cases) != GROUPS:
        raise ValueError("case counts differ from the five required groups")
    index = read_manuals(data)
    conflict = set(json.loads((data / "planned_conflict.json").read_text())["sections"])
    all_values = set()
    for section in index.values():
        terms, _ = section.rows(None)
        all_values.update(terms)
        all_values.update(re.findall(r"\b\d+(?:\.\d+)? (?:N·m|kPa)\b", section.body))
    for case in cases:
        try:
            validate_case(case, index, all_values, conflict)
        except (KeyError, ValueError) as exc:
            raise ValueError(f"{case.id}: {exc}") from exc
    return len(cases)
