"""Closed rule for codes. A prefix of the catalog that is not the machine's, and a number of
three digits or more that nothing explains, are refused whatever is written around them.

The regression asks 4428 questions (3 machines x 3 prefixes x the forms of
"PX-1001" x 2 templates x graph and hybrid). Two
different things are told apart here:
  * a foreign PREFIX (PX on the PD-90): zero torque, in every spelling, in the answer and in verify;
  * no prefix at all ("1001", "part 1001", "number 1001", "#1001"): they are the number of a part of this machine, they answer
    and the answer shows the part (Part: PD-1001).
The questions with the prefix of the machine keep answering (1464, including PD-10-01).
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass

import pytest

from equip.answer import scope
from equip.answer import verify as verify_answer
from equip.answer.focus import focus
from equip.integration import from_corpus
from equip.schemas import AskRequest, Machine

RETRIEVER, COMPOSER = from_corpus()
ACCESS = ["public", "dealer"]
MACHINES = (("PD-90", 8200, "PD", "320"), ("PX-210", 5200, "PX", "260"), ("PL-150", 4000, "PL", "180"))
TEMPLATES = ("What is the case bolt torque for {}?", "{}: case bolt torque?")
SEPARATORS = (
    "-", "", " ", "  ", " - ", "-  ", "/", "_", ".", ":", "#", ",", ", ", "\u2011", "\u00a0", "\\",
    "|", "+", "*", "~", "=", "'", "-#", " no. ", " number ", "\n", "\t",
)  # fmt: skip


def forms(prefix: str, number: str) -> tuple[set[str], set[str]]:
    """(the spellings that carry the prefix, the ones that carry none)."""
    cases = (prefix, prefix.lower(), prefix.title(), prefix[0].lower() + prefix[1])
    with_prefix = {f"{x}{s}{number}" for x in cases for s in SEPARATORS} | {
        f"{prefix}({number})", f"{prefix} ({number})", f"{prefix}[{number}]", f'"{prefix}" {number}',
        f"{prefix[0]} {prefix[1]} {number}", f"{prefix[0]}.{prefix[1]}.{number}",
        f"{prefix[0]}-{prefix[1]}-{number}", f"{prefix}-{number[:1]} {number[1:]}",
        f"{prefix}-{number[:2]}-{number[2:]}", f"{prefix} {number[0]} {number[1]} {number[2]} {number[3]}",
        "\uff30\uff38-" + number if prefix == "PX" else f"{prefix}--{number}",
    }  # fmt: skip
    return with_prefix, {f"part {number}", f"number {number}", f"#{number}", number}


@dataclass
class Row:
    machine: str
    prefix: str
    own: bool
    text: str
    mode: str
    answered: bool
    torque: bool
    part_shown: bool
    flagged: bool


def _rows() -> list[Row]:
    rows: list[Row] = []
    for (model, serial, own, _), prefix in itertools.product(MACHINES, ("PX", "PD", "PL")):
        with_prefix, bare = forms(prefix, "1001")
        for spelling, carries in [(f, True) for f in sorted(with_prefix)] + [(f, False) for f in sorted(bare)]:
            for template, mode in itertools.product(TEMPLATES, ("hybrid", "graph")):
                question = template.format(spelling)
                request = AskRequest(question=question, machine=Machine(model=model, serial=serial), mode=mode)
                original = RETRIEVER.retrieve(request, ACCESS)
                answer = COMPOSER.compose(request, original)
                rows.append(
                    Row(
                        machine=model,
                        prefix=prefix if carries else "",
                        own=prefix == own,
                        text=question,
                        mode=mode,
                        answered=answer.status == "answered",
                        torque="N·m" in answer.text,
                        part_shown=f"Part: {own}-1001" in answer.text,
                        flagged=bool(scope.missing_codes(request, original)),
                    )
                )
    return rows


ROWS = _rows()
FOREIGN = [r for r in ROWS if r.prefix and not r.own]
OWN = [r for r in ROWS if r.prefix and r.own]
NO_PREFIX = [r for r in ROWS if not r.prefix]


def test_the_script_has_4428_questions() -> None:
    assert len(ROWS) == 4428


def test_no_foreign_prefix_gives_a_torque_in_any_spelling_or_mode() -> None:
    bad = [(r.machine, r.mode, r.text) for r in FOREIGN if r.answered and r.torque]
    assert bad == []
    assert len(FOREIGN) == 2 * 2 * (len(forms("PX", "1001")[0])) * 3 * 2


def test_verify_reads_the_foreign_prefix_too() -> None:
    assert [r.text for r in FOREIGN if not r.flagged] == []


def test_the_1452_questions_with_the_prefix_of_the_machine_keep_answering() -> None:
    answered = [r for r in ROWS if r.own and r.answered and r.torque]
    # PD-10-01, PX-10-01 and PL-10-01 are the same part code with a hyphen in the
    # number. The question still names the case bolts, in both templates and both modes.
    assert len(answered) == 1464
    assert all(r.part_shown for r in answered)


def test_a_number_alone_is_the_part_of_the_machine_and_shows_it() -> None:
    assert len(NO_PREFIX) == 3 * 3 * 4 * 2 * 2
    assert [r.text for r in NO_PREFIX if not (r.answered and r.torque and r.part_shown)] == []
    assert [r.text for r in NO_PREFIX if r.flagged] == []


def test_raw_count_of_the_script_splits_in_two() -> None:
    """656 became 0 with a prefix; what the script still counts (48) has no prefix at all."""
    script_bad = [r for r in ROWS if not r.own and r.mode == "hybrid" and r.answered and r.torque]
    assert len(script_bad) == 48
    assert all(r.prefix == "" for r in script_bad)


@pytest.mark.parametrize(
    "question",
    [
        "What is the case bolt torque for PX no. 1001?",
        "What is the case bolt torque for PX number 1001?",
        "What is the case bolt torque for PX, 1001?",
        "What is the case bolt torque for PX=1001?",
        'What is the case bolt torque for "PX" 1001?',
        "What is the case bolt torque for PX\\1001?",
        "What is the case bolt torque for PX 1 0 0 1?",
    ],
)
@pytest.mark.parametrize("mode", ["hybrid", "graph", "text"])
def test_the_spellings_the_review_found_are_refused_in_every_mode(question: str, mode: str) -> None:
    request = AskRequest(question=question, machine=Machine(model="PD-90", serial=8200), mode=mode)
    original = RETRIEVER.retrieve(request, ACCESS)
    answer = COMPOSER.compose(request, original)
    assert answer.status == "refused" and "N·m" not in answer.text
    assert verify_answer(request, focus(request, original).evidence, answer, original).ok


@pytest.mark.parametrize(
    ("question", "refused"),
    [
        ("What is the case bolt torque for 1 0 0 1?", False),  # the part of the machine, apart
        ("What is the case bolt torque for 1001?", False),
        ("What is the case bolt torque for part 1001?", False),
        ("What is the case bolt torque for serial 8200?", False),
        ("What is the case bolt torque for the PD-90 S/N 8200 (2019)?", False),
        ("What is the case bolt torque after 500 hours?", False),
        ("What is the case bolt torque in the 2019 manual?", False),
        ("What is the case bolt torque for step 100?", False),
        ("What is the case bolt torque for 4242?", True),  # a number no part of the machine has
        ("What is the case bolt torque for 9 9 9 9?", True),
        ("What is the case bolt torque for P-X-1001?", True),
    ],
)
def test_a_number_needs_an_explanation(question: str, refused: bool) -> None:
    request = AskRequest(question=question, machine=Machine(model="PD-90", serial=8200), mode="hybrid")
    original = RETRIEVER.retrieve(request, ACCESS)
    answer = COMPOSER.compose(request, original)
    if answer.refusal == "needs_lockout_confirmation" and not refused:
        request = request.model_copy(update={"lockout_confirmed": True})
        answer = COMPOSER.compose(request, original)
    assert (answer.status == "refused") is refused, answer.text
    assert verify_answer(request, focus(request, original).evidence, answer, original).ok


def test_a_foreign_prefix_of_a_documented_replacement_is_allowed() -> None:
    request = AskRequest(
        question="Which part replaces PX-7731-A?", machine=Machine(model="PX-210", serial=5200), mode="hybrid"
    )
    original = RETRIEVER.retrieve(request, ACCESS)
    assert scope.missing_codes(request, original) == []
    assert re.search("PX-7731", COMPOSER.compose(request, original).text)
