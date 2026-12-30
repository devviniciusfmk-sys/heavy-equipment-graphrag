"""The machine model and the serial number in the question never count as content words,
and everyday questions of the corpus are not refused as out of scope.

REAL = imported nodes, edges and ranges in tests/fixtures/real; SIMULATED = retrieval.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from equip.answer import TemplateComposer
from equip.answer.focus import focus
from equip.answer.refusal import is_out_of_scope
from equip.schemas import AskRequest, Evidence, Machine

FILES = sorted((Path(__file__).parent.parent / "fixtures" / "real").glob("real-*.json"))


def load(path: Path) -> tuple[dict, Evidence]:  # type: ignore[type-arg]
    raw = json.loads(path.read_text())
    return raw["case"], Evidence.model_validate(raw["evidence"])


def specs_of(case: dict, e: Evidence) -> list[tuple[str, str]]:  # type: ignore[type-arg]
    """(spec words, kind) of every spec of the case procedure, from the node id."""
    units = {f.node_id: f.unit or "" for f in e.facts}
    found = []
    for p in e.paths:
        for s in p.steps:
            if s.src == case["procedure"] and s.rel == "HAS_SPEC":
                words = s.dst.split(":", 1)[1].split("-")
                words = [w for w in words if not re.fullmatch(r"(px|pl|pd)\d+", w)]
                kind = "pressure" if "pressure" in units.get(s.dst, "").lower() or units.get(
                    s.dst, ""
                ) in {"kPa", "MPa", "bar", "psi"} else "torque"
                found.append((" ".join(words), kind))
    return found


def written(model: str, how: str) -> str:
    letters, digits = model.split("-")
    return {"hyphen": model, "joined": letters + digits, "lower": model.lower(), "spaced": f"{letters} {digits}"}[how]


# Every specification of the corpus, asked with the model written out in four ways.
@pytest.mark.parametrize("how", ["hyphen", "joined", "lower", "spaced"])
@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_spec_question_with_the_model_is_answered(path: Path, how: str) -> None:
    case, e = load(path)
    for words, kind in specs_of(case, e):
        question = f"What is the {written(case['model'], how)} {words} {kind}?"
        q = AskRequest(question=question, machine=Machine(model=case["model"], serial=case["serial"]))
        a = TemplateComposer().compose(q, e)
        if case["expect"] == "conflicting_sources":
            assert a.refusal in {"conflicting_sources", None}, (question, a.text)
        else:
            assert a.status == "answered", (question, a.refusal, a.text)
            assert a.safety, (question, a.text)


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_serial_in_the_question_is_not_a_content_word(path: Path) -> None:
    case, e = load(path)
    plain = AskRequest(
        question=case["question"], machine=Machine(model=case["model"], serial=case["serial"])
    )
    with_serial = plain.model_copy(
        update={"question": f"{case['question'][:-1]} for serial number {case['serial']}?"}
    )
    assert focus(with_serial, e).evidence.paths == focus(plain, e).evidence.paths


def test_the_model_is_only_stripped_as_a_whole_token() -> None:
    """PD-90 is not the start of the part code PD-9001, and a number that is not a serial stays."""
    from equip.answer.focus import _question_words

    models = {"PD-90", "PX-210"}
    assert _question_words("What is the PD-90 relief pressure?", models) == {"relief"}
    assert _question_words("Which part is PD-9001?", models) == {"pd", "9001"}
    assert "5000" in _question_words("Swing torque before 5000?", models)
    assert "5000" not in _question_words("Swing torque on serial 5000?", models)


def test_another_machine_model_is_not_a_content_word_and_not_a_scope_change() -> None:
    """A question that names another known model still gets the machine of the request."""
    case, e = load(FILES[0])
    q = AskRequest(
        question=case["question"].replace(case["model"], "PL-150"),
        machine=Machine(model=case["model"], serial=case["serial"]),
    )
    f = focus(q, e)
    assert f.evidence.machine == e.machine
    assert {s.model for p in f.evidence.paths for s in p.steps} <= {case["model"]}


# Refusals that are right and stay (negative cases).
@pytest.mark.parametrize(
    "question",
    [
        "What is the weather today?",
        "Write me a poem about the sea.",
        "Recipe for nutmeg cake",
        "Who won the football game?",
        "What is the shimmer of the sea?",
        "Tell me a joke.",
        "How do I adjust my diet?",
        "What is the Boltzmann constant?",
        "How do I train a parrot?",
    ],
)
def test_real_out_of_scope_questions_stay_refused(question: str) -> None:
    assert is_out_of_scope(question)


# Everyday questions of the corpus (whole words of procedures, specs, tools) stay in scope.
@pytest.mark.parametrize(
    "question",
    [
        "How do I adjust linkage?",
        "How do I adjust the linkages?",
        "How do I shim the slew bearing?",
        "How do I free the spool?",
        "How do I recharge the accumulator?",
        "How do I bleed the suction line?",
        "How do I reseal the cylinder?",
        "How do I replace the bushings?",
        "How do I replace the sprocket?",
        "What is the relief pressure?",
        "How do I service the injectors?",
        "How do I service the cooling pack?",
        "How do I replace the brake disc?",
    ],
)
def test_corpus_questions_are_in_scope(question: str) -> None:
    assert not is_out_of_scope(question)


# A service verb in another form, or a named component, is still the domain.
@pytest.mark.parametrize(
    "question",
    [
        "What should the pin on the lift arm be torqued to?",
        "What should the bucket pins be torqued to?",
        "How tight is the lift arm pin?",
        "Torquing the arm pin, what value applies?",
        "What is the coupling torque on the lift arm?",
        "How many newton metres for the tow mirror bolts?",
        "How many newton meters for the mirror screws?",
        "What torque for the tow mirror nuts?",
        "Which checks come before I take the lock off?",
    ],
)
def test_inflected_service_words_stay_in_scope(question: str) -> None:
    assert not is_out_of_scope(question)


def test_every_procedure_of_the_corpus_is_in_scope() -> None:
    procedures = set()
    for path in FILES:
        _, e = load(path)
        procedures |= {
            n.split(":", 1)[1] for p in e.paths for s in p.steps for n in (s.src, s.dst)
            if n.startswith("procedure:")
        }
    assert len(procedures) >= 20
    for name in sorted(procedures):
        assert not is_out_of_scope(f"How do I {name.replace('-', ' ')}?"), name
