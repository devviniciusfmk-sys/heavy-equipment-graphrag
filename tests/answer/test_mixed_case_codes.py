"""A code the question writes in lower or mixed case with a separator, or with the
letters apart in lower case, is read as the code it is (px:1001, Px (1001), p x 1001), in the
answer and in verify. The code is not in the evidence of the PD-90, so the answer refuses."""

from __future__ import annotations

import itertools

import pytest

from equip.answer import scope
from equip.answer.focus import focus
from equip.answer.verify import verify as verify_answer
from tests.answer.test_unknown_names import MODES, _ask

CASED = ["PX", "px", "Px", "pX"]
JOINS = [":", ": ", " :", "#", " #", " (", "(", " [", "/", " / ", "_", " ", ""]
APART = ["p x", "P x", "p X", "P X", "p-x", "p.x"]


def _spellings() -> list[str]:
    out = []
    for letters, join in itertools.product(CASED, JOINS):
        if join in ("", " "):
            continue  # "px 1001" and "px1001" are old tests
        close = ")" if "(" in join else "]" if "[" in join else ""
        out.append(f"{letters}{join}1001{close}")
    out.extend(f"{a} 1001" for a in APART)
    out.extend(f"{a}-1001" for a in APART)
    return out


SPELLINGS = _spellings()


@pytest.mark.parametrize("code", ["px:1001", "Px (1001)", "p x 1001"])
def test_the_three_blocked_spellings_read_as_one_code(code: str) -> None:
    assert scope.tidy_question(f"for {code}?").startswith("for PX-1001")


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("code", SPELLINGS)
def test_a_code_of_another_machine_in_any_spelling_is_refused(code: str, mode: str) -> None:
    request, original, answer = _ask(f"What is the case bolt torque for {code}?", "PD-90", 8200, mode)
    assert answer.status == "refused" and answer.refusal == "no_evidence", (code, answer.text)
    assert "320" not in answer.text and "260" not in answer.text
    assert verify_answer(request, focus(request, original).evidence, answer, original).ok


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("code", ["sb 99", "Sb 99", "sB:99", "s b 99", "S b 99", "Sb (99)"])
def test_a_bulletin_that_does_not_exist_is_refused_in_any_case(code: str, mode: str) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {code}?", "PD-90", 8200, mode)
    assert answer.status == "refused", (code, answer.text)


@pytest.mark.parametrize("code", ["pd:1001", "Pd (1001)", "p d 1001", "PD-1001", "PD 1001"])
def test_a_part_of_the_machine_in_the_same_spellings_still_answers(code: str) -> None:
    _, _, answer = _ask(f"What is the case bolt torque for {code}?", "PD-90", 8200, "hybrid")
    assert answer.status == "answered" and "320 N·m" in answer.text, (code, answer.text)


@pytest.mark.parametrize(
    "text",
    ["no: 12 bolts", "a b 12", "M x 12 bolts", "torque: 320", "step: 12", "see (1001)", "is a 12"],
)
def test_words_and_thread_sizes_are_not_read_as_codes(text: str) -> None:
    assert scope.tidy_question(text) == text
