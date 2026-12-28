"""Ask the real PostgreSQL graph and verified template about two machine serials."""

import sys

from equip.integration import from_postgres
from equip.schemas import Answer, AskRequest, Evidence, GraphPath, Machine


def supporting_path(answer: Answer, evidence: Evidence, expected: str) -> GraphPath | None:
    if answer.status != "answered" or expected not in answer.text:
        return None
    sources = {cite.section_id for cite in answer.citations if expected in cite.quote}
    specs = {
        (fact.node_id, fact.section_id)
        for fact in evidence.facts
        if fact.kind == "spec"
        and fact.value is not None
        and fact.section_id in sources
        and f"{fact.value:g} {fact.unit}" == expected
    }
    for path in answer.paths:
        if [step.rel for step in path.steps] != ["INDICATES", "FIXED_BY", "HAS_SPEC"]:
            continue
        fault, cause, procedure = path.steps
        if (
            fault.src == "fault:E42"
            and fault.dst == cause.src
            and cause.dst == procedure.src
            and (procedure.dst, procedure.section_id) in specs
        ):
            return path
    return None


def main() -> None:
    retriever, composer = from_postgres()
    question = "For fault E42, what torque applies to the swing motor seal?"
    print("Synthetic service manuals. Do not use these values on a real machine.")
    failures = []
    for serial, expected, other in ((4200, "210 N·m", "245 N·m"), (5200, "245 N·m", "210 N·m")):
        request = AskRequest(
            question=question, machine=Machine(model="PX-210", serial=serial), mode="graph"
        )
        evidence = retriever.retrieve(request, ["public", "dealer"])
        answer = composer.compose(request, evidence)
        print(f"\nPX-210 | serial {serial} | {question}")
        for warning in answer.safety:
            print(warning if warning.startswith("Safety:") else f"Safety: {warning}")
        print(answer.text)
        for cite in answer.citations:
            print(f"{cite.section_id}: {cite.quote}")
        path = supporting_path(answer, evidence, expected)
        if path is not None:
            print(" -> ".join([path.steps[0].src, *(step.dst for step in path.steps)]))
        visible = "\n".join(
            [
                answer.text,
                *answer.safety,
                *(c.quote for c in answer.citations),
                *answer.confidence_reasons,
            ]
        )
        if (
            answer.status != "answered"
            or expected not in answer.text
            or other in visible
            or "190 N·m" in visible
            or not answer.citations
            or path is None
        ):
            failures.append(str(serial))
    if failures:
        sys.exit("Serial comparison did not pass for " + ", ".join(failures))


if __name__ == "__main__":
    main()
