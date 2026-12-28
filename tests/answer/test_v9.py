"""C v9: the six defects of the section 8 review of C v8 (0b5216f), one test each.

Real = A 381d6d0 data (32 safety edges, tests/fixtures/real). Simulated = block B retrieval.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from equip.answer import TemplateComposer
from equip.answer.focus import focus
from equip.answer.verify import enforce, verify
from equip.schemas import Answer, AskRequest, Citation, Evidence

FILES = sorted((Path(__file__).parent.parent / "fixtures" / "real").glob("real-*.json"))
WARNING = "Safety: hydraulic lockout."


def load(path: Path) -> tuple[dict, Evidence]:  # type: ignore[type-arg]
    raw = json.loads(path.read_text())
    return raw["case"], Evidence.model_validate(raw["evidence"])


def sim(name: str = "torque_5200") -> Evidence:
    root = Path(__file__).parent.parent / "fixtures" / "evidence"
    return Evidence.model_validate_json((root / f"{name}.json").read_bytes())


def ask(e: Evidence, question: str = "Fault E42, swing motor torque?") -> AskRequest:
    return AskRequest(question=question, machine=e.machine.model_copy())


def failed(a: Answer) -> None:
    assert (a.status, a.refusal) == ("refused", "failed_verification"), a.text
    assert not (a.paths or a.safety or a.citations)


def questions(case: dict, e: Evidence) -> dict[str, str]:  # type: ignore[type-arg]
    code = next(
        s.dst.split(":")[1]
        for p in e.paths
        for s in p.steps
        if s.src == case["procedure"] and s.rel == "USES_PART"
    )
    model = case["model"]
    return {
        "procedure": case["question"],
        "part": f"Which part is {code}?",
        "spec": f"What is the torque specification for the {model}?",
    }


# 1. A procedure never comes without its warning: 32 entries x 3 questions.
@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
@pytest.mark.parametrize("kind", ["procedure", "part", "spec"])
def test_no_unprotected_procedure(path: Path, kind: str) -> None:
    case, e = load(path)
    q = ask(e, questions(case, e)[kind])
    a = TemplateComposer().compose(q, e)
    if a.status == "answered" and "Procedure:" in a.text:
        assert a.safety == [WARNING], a.text
        assert verify(q, e, a).ok
    # whatever was answered also passes the check against the ORIGINAL evidence
    if a.status == "answered":
        assert enforce(q, e, a).status == "answered"


def test_focus_keeps_required_safety_paths() -> None:
    case, e = load(FILES[2])
    q = ask(e, case["question"])
    kept = focus(q, e).evidence
    assert any(s.rel == "REQUIRES_SAFETY" for p in kept.paths for s in p.steps)


# 2. Numeric ids (spec:11 / spec:12) decide a conflict, a free name does not.
def test_numeric_ids_conflict_regardless_of_free_name() -> None:
    e = sim("conflict_5200")
    for f in e.facts:
        f.name = "Free label of the fact"
    a = TemplateComposer().compose(ask(e), e)
    assert a.refusal == "conflicting_sources"


# 3. A refusal shows a value only when the citation proves it.
def test_refusal_invented_citation_fails_verification() -> None:
    e = sim("conflict_5200")
    q = ask(e)
    a = TemplateComposer().compose(q, e).model_copy(deep=True)
    assert a.refusal == "conflicting_sources"
    a.citations = [Citation(section_id="fiction#x", quote="A fabricated sentence here.")]
    failed(enforce(q, e, Answer.model_validate(a.model_dump())))


def test_refusal_value_without_citation_is_not_shown() -> None:
    e = sim("conflict_5200")
    a = TemplateComposer().compose(ask(e), e)
    assert a.refusal == "conflicting_sources"
    assert "245" not in a.text and "260" not in a.text


# 4. A serial limit is not a torque, in any spelling.
@pytest.mark.parametrize("value", ["5000 N·m", "5000 N m", "5000 NM", "5000"])
def test_serial_limit_cannot_become_torque(value: str) -> None:
    e = sim()
    q = ask(e)
    a = TemplateComposer().compose(q, e).model_copy(deep=True)
    a.text = a.text.replace("245 N·m", value)
    failed(enforce(q, e, Answer.model_validate(a.model_dump())))


# 5. A free Fact.name never authorizes a part code.
def test_part_code_from_free_name_is_rejected() -> None:
    e = sim()
    e.facts.append(e.facts[0].model_copy(update={"name": "PX-9999-X"}))
    q = ask(e)
    a = TemplateComposer().compose(q, sim()).model_copy(deep=True)
    a.text += "\nInstall PX-9999-X."
    failed(enforce(q, e, Answer.model_validate(a.model_dump())))


# 6. The chain is required whatever the capitalization.
@pytest.mark.parametrize("part", ["PX-7731-A", "px-7731-a", "Px-7731-A"])
def test_chain_required_in_any_case(part: str) -> None:
    e = sim()
    q = ask(e, f"Can I use {part} for the swing seal?")
    a = TemplateComposer().compose(q, e)
    if a.status == "answered":
        assert "PX-7731-C" in a.text
    q2 = ask(e)
    b = TemplateComposer().compose(q2, e).model_copy(deep=True)
    b.text = "\n".join(x for x in b.text.splitlines() if "Replacement chain" not in x)
    b.text += f"\nInstall {part}."
    failed(enforce(q2, e, Answer.model_validate(b.model_dump())))
