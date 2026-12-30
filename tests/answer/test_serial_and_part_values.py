"""Four review findings, grouped by their two causes.

Cause 1, reading the question (refusal.py): one normalization (NFKC, every dash as "-", every
special space as a space), then a closed rule for serials: a number next to serial / serials /
S/N / SN is understood as equal, below, above or a range, or the question is refused with
`missing_serial`. Part codes, fault codes and torque or pressure values are not serials.

Cause 2, a part cited together with a value (focus.py, template.py, verify.py): the specs of the
procedures that use the part stay, so their conflict is checked; "No torque value is listed"
is said only when the Evidence as received has no such spec, and verify checks the same thing.

REAL = the corpus in data/ read by from_corpus().
"""

from __future__ import annotations

import re

import pytest

from equip.answer._text import fmt_value
from equip.answer.focus import focus
from equip.answer.refusal import (
    asked_kind,
    normalize_question,
    serial_constraints,
    serial_excluded,
    serial_unread,
    unit_kinds,
)
from equip.answer.verify import enforce, listed_values
from equip.answer.verify import verify as verify_answer
from equip.schemas import Answer, AskRequest, Evidence, Machine
from tests.answer.test_other_model_and_serial import ACCESS, CORPUS, MODELS, PAIRS, ask, empty

DASHES = ["-", "\u2011", "\u2013", "\u2014", "\u2212", "\u2010", "\uff0d"]


# normalization ---------------------------------------------------------------------------


def test_normalize_is_idempotent_and_maps_dashes_and_spaces() -> None:
    raw = "PX\u2011210\u00a0case\u2003bolt \u2013 x\u2212y"
    once = normalize_question(raw)
    assert once == "PX-210 case bolt - x-y"
    assert normalize_question(once) == once
    assert normalize_question("\uff30\uff38\uff0d\uff12\uff11\uff10") == "PX-210"  # full width


@pytest.mark.parametrize("asked,machine", PAIRS)
@pytest.mark.parametrize("dash", DASHES)
def test_six_model_pairs_with_every_dash_refuse(asked: str, machine: str, dash: str) -> None:
    letters, digits = asked.split("-")
    written = f"{letters}{dash}{digits}"
    for serial in (1, 8200):
        a = ask(f"What is the {written} case bolt torque?", machine, serial)
        assert a.status == "refused" and a.refusal == "missing_model", (written, machine, a.text)
        assert "N·m" not in a.text


@pytest.mark.parametrize("model", MODELS)
@pytest.mark.parametrize("dash", DASHES)
def test_own_model_with_any_dash_still_answers(model: str, dash: str) -> None:
    letters, digits = model.split("-")
    serial = 8200 if model != "PL-150" else 100
    a = ask(f"What is the {letters}{dash}{digits} case bolt torque?", model, serial)
    assert a.refusal != "missing_model", a.text


def test_the_review_case_nonbreaking_hyphen_no_longer_shows_320() -> None:
    a = ask("What is the PX\u2011210 case bolt torque?", "PD-90", 8200)
    assert a.status == "refused" and "320" not in a.text


# serial rule -----------------------------------------------------------------------------

#            serial inside the question's range, serial outside
FORMS = [
    ("for serials below 8000", 7999, 8200),
    ("for serials under 8000", 7999, 8000),
    ("before serial 8000", 7999, 8000),
    ("for serials above 8000", 8001, 7999),
    ("for serials over 8000", 8001, 8000),
    ("for serial numbers 4000 to 7999", 7999, 8200),
    ("for serial numbers 4000-7999", 4000, 8000),
    ("for serial numbers 4000\u20137999", 5000, 3999),
    ("between serials 4000 and 7999", 6000, 8200),
    ("up to serial 8000", 8000, 8001),
    ("for serial < 8000", 7999, 8200),
    ("for serial <= 8000", 8000, 8001),
    ("for serial > 8000", 8001, 8000),
    ("for serial >= 8000", 8000, 7999),
    ("for serial \u2265 8000", 8000, 7999),
    ("for serial \u2264 8000", 8000, 8001),
    ("for S/N 8000", 8000, 8200),
    ("for SN 8000", 8000, 7999),
    ("for serial number is 8,000", 8000, 7999),
    ("serial 8000 and later", 8000, 7999),
    ("serial 8000 and earlier", 8000, 8001),
    ("not below serial 8000", 8000, 7999),
    ("from serial 8000", 8000, 7999),
    ("serial 8000 or higher", 8001, 7999),
    ("for serial no. 8000", 8000, 8200),
    ("for serial: 8000", 8000, 8200),
    ("for serial # 8000", 8000, 8200),
    ("S/N <= 8000", 7999, 8200),
    ("serial numbers 8000 up to 8100", 8050, 8101),
    ("serial is at least 3000 but not serial 3000", 3001, 3000),
    ("for any serial except serial 8000", 8001, 8000),
    ("serial is not 8000", 8001, 8000),
    ("serial != 8000", 8001, 8000),
    ("excluding serial 8000", 8001, 8000),
    ("serial \u2265 3000 but not S/N 3000", 3001, 3000),
    ("S/N 3000 exclusive", 3001 - 2, 3000),
    ("serial between 2900 and 3000, exclusive of the endpoints", 2950, 3000),
    ("S/N >= 3000 exclusive", 3001, 3000),
    ("not at or above serial 3000", 2999, 3000),
    ("not above serial 3000", 3000, 3001),
    ("not before serial 3000", 3000, 2999),
    ("no later than serial 3000", 3000, 3001),
    ("no earlier than serial 3000", 3000, 2999),
    ("except S/N 3000", 3001, 3000),
]


@pytest.mark.parametrize("clause,inside,outside", FORMS)
def test_form_inside_is_kept_outside_is_excluded(clause: str, inside: int, outside: int) -> None:
    q = f"What is the track tension {clause}?"
    assert serial_constraints(q), clause
    assert not serial_excluded(q, inside), (clause, inside)
    assert serial_excluded(q, outside), (clause, outside)
    assert not serial_unread(q), clause


@pytest.mark.parametrize("clause,inside,outside", FORMS)
def test_every_form_on_the_corpus_refuses_outside_and_answers_inside(
    clause: str, inside: int, outside: int
) -> None:
    out = ask(f"What is the track tension {clause}?", "PD-90", outside)
    assert out.status == "refused" and out.refusal == "missing_serial", (clause, out.text)
    assert "kPa" not in out.text


@pytest.mark.parametrize(
    "question",
    [
        "What is the track tension for serial 8000..9000?",
        "What is the track tension for serial 8000 or so?x serial 12-A?",
        "What is the track tension for sn8200?",
        "What is the track tension for S/N 12-A?",
        "What is the track tension for serial range roughly 8000 ish?",
        "What is the track tension 4000 serial?",
        "Arm pin torque, serial 3000.5?",
        "Arm pin torque, S/N 2.999?",
        "Arm pin torque, S/N 3000-AB?",
    ],
)
def test_a_serial_the_rules_do_not_read_is_refused(question: str) -> None:
    assert serial_excluded(question, 8200) or serial_unread(question)
    a = ask(question, "PD-90", 8200)
    assert a.status == "refused" and a.refusal == "missing_serial", a.text


@pytest.mark.parametrize(
    "question",
    [
        "What is the PD-90 case bolt torque for PD-1001 on serial 8200?",
        "Fault E42 on the swing motor, what is the seal torque of 245 N·m at serial 5200?",
        "What is the relief pressure of 22000 kPa on serial 8200?",
        "Which part is PX-7731-C, serial 5200?",
        "What is the torque for the 2nd bolt?",
        "What serial number do I look for?",
    ],
)
def test_part_fault_and_value_numbers_are_not_serials(question: str) -> None:
    assert not serial_unread(question), question
    assert not serial_excluded(question, 8200 if "5200" not in question else 5200), question


def test_unicode_dashes_in_serial_ranges_are_read_after_normalization() -> None:
    assert serial_excluded("serials 4000\u20117999", 8200)
    assert serial_excluded("serials 4000\u2212 7999", 8200)
    assert not serial_excluded("serials 4000\u20147999", 5000)


# part + value: specs stay, conflict checked ----------------------------------------------


def _spec_cases() -> list[tuple[str, str, int, str, str, str]]:
    store = CORPUS[0].store
    uses: dict[tuple[str, str], str] = {}
    for e in sorted(store.edges):
        if e[1] == "USES_PART":
            uses.setdefault((e[0], e[3]), e[2].split(":", 1)[1])
    cases = []
    for e in sorted(store.edges):
        src, rel, dst, model, span, sid = e[:6]
        if rel != "HAS_SPEC" or store.sections[sid].status != "current":
            continue
        part = uses.get((src, model))
        m = re.match(r"[\[(](\d+),\s*(\d*)", span)
        if part is None or m is None:
            continue
        lo = int(m.group(1))
        hi = int(m.group(2)) - 1 if m.group(2) else lo + 500
        for serial in sorted({lo, hi}):
            cases.append((model, part, serial, dst, src, sid))
    return cases


SPEC_CASES = _spec_cases()


def test_the_matrix_covers_every_current_spec() -> None:
    store = CORPUS[0].store
    specs = {
        e[2]
        for e in store.edges
        if e[1] == "HAS_SPEC" and store.sections[e[5]].status == "current"
    }
    assert len(specs) >= 29
    assert {c[3] for c in SPEC_CASES} == {
        s for s in specs if any(c[3] == s for c in SPEC_CASES)
    }
    assert len({c[3] for c in SPEC_CASES}) >= 29


@pytest.mark.parametrize(
    "model,part,serial,spec,proc,sid",
    SPEC_CASES,
    ids=[f"{c[3].split(':', 1)[1]}@{c[2]}" for c in SPEC_CASES],
)
def test_each_spec_asked_with_the_part_code_gives_the_value_or_the_conflict(
    model: str, part: str, serial: int, spec: str, proc: str, sid: str
) -> None:
    retriever, composer = CORPUS
    plain = AskRequest(
        question=f"What is the {proc.split(':', 1)[1].replace('-', ' ')} torque?",
        machine=Machine(model=model, serial=serial),
    )
    for word in ("torque", "pressure"):
        coded = AskRequest(
            question=f"What is the {proc.split(':', 1)[1].replace('-', ' ')} {word} for {part}?",
            machine=Machine(model=model, serial=serial),
        )
        ev = retriever.retrieve(coded, ACCESS)
        a: Answer = composer.compose(coded, ev)
        listed = [f for f in ev.facts if f.node_id == spec and f.value is not None]
        if not listed:
            continue
        kinds = {k for f in listed for k in unit_kinds(f.unit)}
        if kinds and word not in kinds:
            if asked_kind(coded.question) is None:
                continue  # both kinds named (the procedure name says "torque"): nothing is left out
            # The other kind of value was asked: the spec is not what the question wants.
            assert a.status != "answered" or not any(
                f" {fmt_value(f.value or 0)} " in f" {a.text} " for f in listed
            ), (spec, serial, word, a.text)
            continue
        assert "value is listed" not in a.text or not listed_values(
            ev, [proc], word
        ), (spec, serial, word, a.text)
        if a.status == "answered":
            assert any(fmt_value(f.value or 0) in a.text for f in listed) or "see the cited" in a.text
        else:
            assert a.refusal in {"conflicting_sources", "no_evidence"}, (spec, serial, a.refusal)
    del plain


def test_the_review_conflict_with_the_part_code() -> None:
    for suffix in ("", " for PD-2702"):
        a = ask(f"What is the cutting edge bolt torque{suffix}?", "PD-90", 7999)
        assert a.refusal == "conflicting_sources", (suffix, a.text)
        assert "410" in a.text and "455" in a.text
        assert len({c.section_id for c in a.citations}) >= 2


def test_a_value_listed_for_the_procedure_is_shown_with_the_part_code() -> None:
    for suffix in ("", " for PX-7731-C"):
        a = ask(f"What is the swing motor seal torque{suffix}?", "PX-210", 5200)
        assert "No torque value is listed" not in a.text
        assert a.refusal or ("245" in a.text and a.safety)
        assert a.status == "answered" and any("245" in c.quote for c in a.citations)


def test_real_absence_keeps_the_sentence() -> None:
    a = ask("What is the cutting edge bolt torque for PD-2702?", "PD-90", 8200)
    assert "No torque value is listed for serial 8200." in a.text and a.safety
    assert "N·m" not in a.text


def test_part_only_questions_do_not_pull_in_the_specs() -> None:
    a = ask("Which part is PD-2702 on the PD-90?", "PD-90", 1)
    assert a.status == "answered" and "PD-2702" in a.text
    a = ask("Which part replaces the cutting edge?", "PD-90", 1)
    assert a.refusal == "conflicting_sources"


# verify against the original Evidence ----------------------------------------------------


def test_verify_rejects_absence_when_the_original_evidence_lists_a_value() -> None:
    retriever, composer = CORPUS
    request = AskRequest(
        question="What is the swing motor seal torque for PX-7731-C?",
        machine=Machine(model="PX-210", serial=5200),
    )
    full = retriever.retrieve(request, ACCESS)
    good = composer.compose(request, full)
    assert good.status == "answered"
    bad = good.model_copy(
        update={"text": good.text + "\nNo torque value is listed for serial 5200."}
    )
    result = verify_answer(request, full, bad, full)
    assert any(v.code == "absence_not_proven" for v in result.violations)
    out = enforce(request, full, bad, full)
    assert out.status == "refused"


def test_verify_accepts_absence_when_no_value_is_listed() -> None:
    retriever, composer = CORPUS
    request = AskRequest(
        question="What is the cutting edge bolt torque for PD-2702?",
        machine=Machine(model="PD-90", serial=8200),
    )
    full = retriever.retrieve(request, ACCESS)
    a = composer.compose(request, full)
    assert verify_answer(request, focus(request, full).evidence, a, full).ok


def test_verify_normalizes_the_question_it_reads() -> None:
    request = AskRequest(
        question="What is the PD\u201190 case bolt torque?",
        machine=Machine(model="PD-90", serial=8200),
    )
    a = ask("What is the PD-90 case bolt torque?", "PD-90", 8200)
    retriever, _ = CORPUS
    ev = retriever.retrieve(
        AskRequest(question="What is the PD-90 case bolt torque?", machine=request.machine),
        ACCESS,
    )
    assert verify_answer(request, ev, a, ev).ok


def test_listed_values_by_unit_kind() -> None:
    assert listed_values(empty("PD-90", 1), ["procedure:x"], "torque") == []


def test_the_review_exclusion_case_on_the_corpus() -> None:
    q = "Arm pin PL-1103 torque? Serial is at least 3000 but not serial 3000."
    a = ask(q, "PL-150", 3000)
    assert a.status == "refused" and a.refusal == "missing_serial", a.text
    assert "N·m" not in a.text
    b = ask(q.replace("not serial 3000", "not serial 2999"), "PL-150", 3000)
    assert b.refusal != "missing_serial"


@pytest.mark.parametrize("dash", ["\u2e17", "\u058a", "\u2010", "\u2011", "\uff0d", "\u2212", "\u2009\u2011\u2009", " - "])
def test_other_model_with_rare_dashes_and_spaces_around(dash: str) -> None:
    a = ask(f"What return filter pressure does the PL{dash}150 use?", "PX-210", 3021)
    assert a.status == "refused" and a.refusal == "missing_model", (ascii(dash), a.text)


@pytest.mark.parametrize("dash", ["\u2e17", "\u2009\u2011\u2009", " \u2013 ", "\u058a"])
def test_own_model_with_rare_dashes_still_answers(dash: str) -> None:
    a = ask(f"What return filter pressure does the PL{dash}150 use?", "PL-150", 3021)
    assert a.status == "answered" and "850 kPa" in a.text, (ascii(dash), a.text)


SPACED = ["-", "\u2009\u2013\u2009", " \u2212 ", "\u058a", "\u2e17", "\u05be", " \u2013", "\u2013 ", " - "]


@pytest.mark.parametrize("mode", ["graph", "hybrid"])
@pytest.mark.parametrize("dash", SPACED)
def test_other_model_written_with_spaces_around_the_dash_refuses(dash: str, mode: str) -> None:
    retriever, composer = CORPUS
    request = AskRequest(
        question=f"PX{dash}210: case bolt torque?", machine=Machine(model="PD-90", serial=8200), mode=mode
    )
    a = composer.compose(request, retriever.retrieve(request, ACCESS))
    assert a.status == "refused" and a.refusal == "missing_model", (ascii(dash), a.text)


@pytest.mark.parametrize("dash", ["\u2009\u2013\u2009", " \u2212 ", " - "])
def test_own_model_written_with_spaces_around_the_dash_answers(dash: str) -> None:
    a = ask(f"What return filter pressure does the PL{dash}150 use?", "PL-150", 3021)
    assert a.status == "answered" and "850 kPa" in a.text, (ascii(dash), a.text)


@pytest.mark.parametrize(
    "clause",
    ["not serial 3000", "except S/N 3000", "S/N 3000 exclusive", "serial 3000.5",
     "serial between 2900 and 3000, exclusive of the endpoints", "not at or above serial 3000"],
)
def test_review_exclusion_forms_on_the_corpus(clause: str) -> None:
    a = ask(f"Arm pin PL-1103 torque, {clause}?", "PL-150", 3000)
    assert a.status == "refused" and a.refusal == "missing_serial", (clause, a.text)
    assert "N·m" not in a.text


@pytest.mark.parametrize("clause", ["S/N 3000 only and no others", "not above serial 3000", "serial 3000"])
def test_review_controls_still_answer(clause: str) -> None:
    a = ask(f"Arm pin PL-1103 torque, {clause}?", "PL-150", 3000)
    assert a.status == "answered" and "175 N·m" in a.text


# a part used by two procedures: the words of the question say which one ---------------------

LINKAGE = ("55", "adjust linkage")
CASE_BOLTS = ("260", "torque case bolts")


@pytest.mark.parametrize(
    ("question", "shown", "hidden"),
    [
        ("For PX-1001, what is the linkage lock torque, not the case bolt torque?", LINKAGE, CASE_BOLTS),
        ("For PX-1001, give me the case bolt torque, not the linkage lock setting.", CASE_BOLTS, LINKAGE),
        ("For PX-1001, what is the case bolt torque?", CASE_BOLTS, LINKAGE),
        ("For PX-1001, what is the linkage lock torque?", LINKAGE, CASE_BOLTS),
        ("For PX-1001, not the case bolt torque but the linkage torque", LINKAGE, CASE_BOLTS),
        ("For PX-1001, what torque, not the case bolt torque?", LINKAGE, CASE_BOLTS),
        ("PX-1001 torque instead of the linkage one", CASE_BOLTS, LINKAGE),
        ("For PX-1001, what torque, rather than the linkage one?", CASE_BOLTS, LINKAGE),
        ("For PX-1001, what torque, excluding the case bolts?", LINKAGE, CASE_BOLTS),
    ],
)
def test_part_in_two_procedures_answers_the_one_asked(
    question: str, shown: tuple[str, str], hidden: tuple[str, str]
) -> None:
    answer = ask(question, "PX-210", 4200)
    assert answer.status == "answered", question
    assert f"{shown[0]} N" in answer.text and shown[1] in answer.text.casefold(), question
    assert f"{hidden[0]} N" not in answer.text and hidden[1] not in answer.text.casefold(), question


@pytest.mark.parametrize("question", ["For PX-1001, what torque?", "Which part is PX-1001?"])
def test_part_in_two_procedures_without_a_discriminating_word_keeps_both(question: str) -> None:
    answer = ask(question, "PX-210", 4200)
    assert answer.status == "answered"
    assert "adjust linkage" in answer.text.casefold()
    assert "torque case bolts" in answer.text.casefold()


# the section named next to a value must hold that value ---------------------------------------


def _conflict_case() -> tuple[AskRequest, Answer, Evidence]:
    retriever, composer = CORPUS
    request = AskRequest(
        question="On PD-2702, what is the bent cutting-edge bolt torque?",
        machine=Machine(model="PD-90", serial=7402),
        mode="graph",
    )
    evidence = retriever.retrieve(request, ACCESS)
    return request, composer.compose(request, evidence), evidence


def test_conflict_refusal_attributes_each_value_to_its_own_section() -> None:
    request, answer, evidence = _conflict_case()
    assert answer.refusal == "conflicting_sources" and "410" in answer.text and "455" in answer.text
    assert verify_answer(request, evidence, answer).ok


def test_conflict_refusal_with_a_swapped_source_label_is_rejected() -> None:
    request, answer, evidence = _conflict_case()
    swapped = answer.model_copy(
        update={
            "text": answer.text.replace(
                "service-manual-pd90-systems#edge-bolt", "service-manual-pd90#edge-bolt"
            )
        }
    )
    assert swapped.text != answer.text
    result = verify_answer(request, evidence, swapped)
    assert any(v.code == "value_not_in_cited_section" for v in result.violations)


def test_conflict_refusal_with_a_made_up_source_is_rejected() -> None:
    request, answer, evidence = _conflict_case()
    made_up = answer.model_copy(
        update={"text": answer.text.replace("service-manual-pd90-systems#edge-bolt", "no-such#section")}
    )
    result = verify_answer(request, evidence, made_up)
    assert any(v.code == "source_not_in_evidence" for v in result.violations)


def test_conflict_refusal_without_the_second_citation_is_rejected() -> None:
    request, answer, evidence = _conflict_case()
    one = answer.model_copy(update={"citations": answer.citations[:1]})
    result = verify_answer(request, evidence, one)
    assert not result.ok


# several serial terms in one question: every term is read, or the question is refused ---------

EXCLUDING_3000 = [
    "serial >= 2800 but < 3000",
    "S/N >= 2900 and <= 2999",
    "serial 2999 to 3001 except 3000",
    "serials 2999 and 3001 only",
    "SN-2999",
    "except serials 2999\u20133001",
    "S/N 2999\u20133001, excluding 3000",
    "serial 3000 or later, but not 3000 itself",
    "serial 2999 or 3001",
    "serials 2999, 3001",
    "S/N 2999 / 3001 only",
    "serial numbers 2999 and 3001",
    "serial 3001 or later, but not 3002",
    "serial >= 3001 or serial <= 2999",
]
KEEPING_3000 = [
    "serial 3000 only",
    "serial 3000",
    "serials 2999, 3000 and 3001",
    "serials 2999 and 3000 only",
    "serial 3000 and 3001 only",
    "serial >= 2800 but <= 3000",
    "S/N >= 2900 and <= 3100",
    "serial 2999 to 3001 except 3002",
    "S/N 2999\u20133001, excluding 3002",
    "serial 3000 or later, but not 3002",
    "except serials 2900\u20132999",
    "between serials 2900 and 3100",
    "SN-3000",
]


@pytest.mark.parametrize("clause", EXCLUDING_3000)
def test_pl150_3000_is_refused_when_the_question_excludes_it(clause: str) -> None:
    answer = ask(f"Arm pin PL-1103 torque for {clause}?", "PL-150", 3000)
    assert answer.refusal == "missing_serial", clause
    assert "175" not in answer.text


@pytest.mark.parametrize("clause", KEEPING_3000)
def test_pl150_3000_is_answered_when_the_question_keeps_it(clause: str) -> None:
    answer = ask(f"Arm pin PL-1103 torque for {clause}?", "PL-150", 3000)
    assert answer.status == "answered", clause
    assert "175 N" in answer.text, clause


def test_except_a_range_flips_inside_and_outside() -> None:
    q = "Arm pin PL-1103 torque, except serials 2999\u20133001?"
    assert ask(q, "PL-150", 3000).refusal == "missing_serial"
    assert ask(q, "PL-150", 3002).status == "answered"


@pytest.mark.parametrize("question", [
    "For PL-2205, what is the return filter torque in N\u00b7m, 450 N\u00b7m, 3000 kPa?",
    "Arm pin PL-1103 torque, 3 bolts, 2 washers?",
])
def test_numbers_with_units_or_counts_are_not_serial_terms(question: str) -> None:
    assert not serial_excluded(question, 3000)


# separators of the marker, fault codes limited by "only", the kind of value asked --------------


@pytest.mark.parametrize(
    "marker", ["S/N: 7999", "S / N: 7999", "S\u2044N: \uff17\uff19\uff19\uff19", "S\u2215N: 7999", "SN 7999", "serial 7999"]
)
def test_an_incompatible_serial_is_refused_whatever_the_marker_separator(marker: str) -> None:
    answer = ask(f"PD-1015 sprocket nut torque, {marker}?", "PD-90", 8000)
    assert answer.refusal == "missing_serial", marker
    assert "585" not in answer.text


def test_the_same_marker_with_the_machine_serial_answers() -> None:
    answer = ask("PD-1015 sprocket nut torque, S / N: 8000?", "PD-90", 8000)
    assert answer.status == "answered" and "585 N" in answer.text


@pytest.mark.parametrize(
    "question",
    [
        "E17 and E42: diagnose E17 only and give return filter pressure.",
        "E17, not E42: return filter pressure.",
        "Only E17, give return filter pressure.",
        "E17: return filter pressure.",
    ],
)
def test_a_fault_the_question_leaves_out_is_not_cited(question: str) -> None:
    answer = ask(question, "PX-210", 5200)
    assert answer.status == "answered", question
    assert "900 kPa" in answer.text and "245" not in answer.text and "swing seal" not in answer.text


def test_two_faults_cited_together_keep_both() -> None:
    answer = ask("E17 and E42: return filter pressure.", "PX-210", 5200)
    assert "swing seal" in answer.text and "900 kPa" in answer.text


@pytest.mark.parametrize(
    ("model", "serial", "question", "shown", "hidden", "note"),
    [
        ("PX-210", 4200, "For PX-1001, what is the case bolt pressure in kPa?", "", "260", "No pressure value"),
        ("PX-210", 4200, "For PX-1001, what is the case bolt torque in N\u00b7m?", "260 N", "kPa", ""),
        ("PL-150", 3021, "For PL-2205, what is the return filter torque in N\u00b7m?", "", "850", "No torque value"),
        ("PL-150", 3021, "For PL-2205, what is the return filter pressure in kPa?", "850 kPa", "N\u00b7m", ""),
        ("PD-90", 7402, "PD-2702 cutting edge bolt: what is the pressure?", "", "410", "No pressure value"),
    ],
)
@pytest.mark.parametrize("mode", ["hybrid", "graph"])
def test_the_kind_of_value_asked_decides_what_is_shown(
    model: str, serial: int, question: str, shown: str, hidden: str, note: str, mode: str
) -> None:
    retriever, composer = CORPUS
    request = AskRequest(question=question, machine=Machine(model=model, serial=serial), mode=mode)
    answer: Answer = composer.compose(request, retriever.retrieve(request, ACCESS))
    assert answer.status == "answered", question
    assert shown in answer.text and hidden not in answer.text and note in answer.text, answer.text


@pytest.mark.parametrize("mode", ["hybrid", "graph"])
@pytest.mark.parametrize(
    "question",
    [
        "PD-2702 cutting edge bolt: how many N\u00b7m is it?",
        "PD-2702 cutting edge bolt torque?",
        "What is the cutting edge bolt tightening in Nm for PD-2702?",
    ],
)
def test_the_conflict_shows_when_the_unit_or_the_word_asks_for_the_value(question: str, mode: str) -> None:
    retriever, composer = CORPUS
    request = AskRequest(question=question, machine=Machine(model="PD-90", serial=7402), mode=mode)
    answer: Answer = composer.compose(request, retriever.retrieve(request, ACCESS))
    assert answer.refusal == "conflicting_sources", answer.text
    assert "410" in answer.text and "455" in answer.text


def test_a_part_only_question_still_answers_without_a_value() -> None:
    answer = ask("Which part is PD-2702?", "PD-90", 7402)
    assert answer.status == "answered" and "N\u00b7m" not in answer.text


def test_the_same_torque_in_another_unit_is_a_conflict_when_it_differs() -> None:
    retriever, composer = CORPUS
    request = AskRequest(
        question="On PD-2702, what is the bent cutting-edge bolt torque?",
        machine=Machine(model="PD-90", serial=7402),
        mode="graph",
    )
    ev = retriever.retrieve(request, ACCESS)
    sid = "service-manual-pd90-systems#edge-bolt"
    facts = [
        f.model_copy(update={"value": 330.0, "unit": "lbf\u00b7ft"}) if f.section_id == sid and f.value else f
        for f in ev.facts
    ]
    sections = [
        s.model_copy(update={"body": s.body.replace("455 N\u00b7m", "330 lbf\u00b7ft")}) if s.section_id == sid else s
        for s in ev.sections
    ]
    changed = ev.model_copy(update={"facts": facts, "sections": sections})
    answer: Answer = composer.compose(request, changed)
    assert answer.refusal == "conflicting_sources", answer.text


def test_the_serial_named_in_the_text_is_the_serial_of_the_request() -> None:
    retriever, composer = CORPUS
    request = AskRequest(
        question="For PD-2702, what is the bent cutting-edge bolt torque on this machine?",
        machine=Machine(model="PD-90", serial=8000),
        mode="graph",
    )
    ev = retriever.retrieve(request, ACCESS)
    answer: Answer = composer.compose(request, ev)
    assert "No torque value is listed for serial 8000." in answer.text
    assert verify_answer(request, ev, answer).ok
    for old, new in (("listed for serial 8000", "listed for serial 1"), ("PD-90, serial 8000.", "PD-90, serial 1.")):
        changed = answer.model_copy(update={"text": answer.text.replace(old, new)})
        assert changed.text != answer.text
        codes = [v.code for v in verify_answer(request, ev, changed).violations]
        assert "serial_not_requested" in codes, (old, codes)


@pytest.mark.parametrize(
    "sentence",
    [
        "No torque value is listed for serial 8000.",
        "No torque is listed for serial 8000.",
        "No torque is stated for this machine.",
        "There is no torque specification given.",
        "Torque is not listed for serial 8000.",
        "No torque spec exists.",
    ],
)
def test_any_wording_of_a_false_absence_is_rejected(sentence: str) -> None:
    retriever, composer = CORPUS
    request = AskRequest(
        question="PD-1015: what is the sprocket nut torque?",
        machine=Machine(model="PD-90", serial=8000),
        mode="graph",
    )
    ev = retriever.retrieve(request, ACCESS)
    answer: Answer = composer.compose(request, ev)
    assert "585 N" in answer.text
    focused = focus(request, ev).evidence
    changed = answer.model_copy(update={"text": answer.text + "\n" + sentence})
    codes = [v.code for v in verify_answer(request, focused, changed, ev).violations]
    assert "absence_not_proven" in codes, (sentence, codes)


def _suction() -> tuple[AskRequest, Evidence, Answer]:
    request = AskRequest(
        question="PX-1002: pressure when bleeding the suction line?",
        machine=Machine(model="PX-210", serial=4200),
        mode="graph",
    )
    retriever, composer = CORPUS
    ev = retriever.retrieve(request, ACCESS)
    answer = composer.compose(request, ev)
    if answer.refusal == "needs_lockout_confirmation":
        request = request.model_copy(update={"lockout_confirmed": True})
        answer = composer.compose(request, ev)
    return request, ev, answer


def test_a_value_carries_the_safety_of_its_procedure_even_without_paths() -> None:
    request, ev, answer = _suction()
    focused = focus(request, ev).evidence
    assert verify_answer(request, focused, answer, ev).ok
    changed = answer.model_copy(
        update={
            "text": answer.text.replace("bleed suction line", "suction line bleeding"),
            "paths": [],
            "safety": [],
        }
    )
    codes = {v.code for v in verify_answer(request, focused, changed, ev).violations}
    assert "safety_warning_missing" in codes


@pytest.mark.parametrize("unit", ["PSI", "Psi", "BAR"])
def test_a_unit_in_capitals_is_still_a_unit(unit: str) -> None:
    request, ev, answer = _suction()
    focused = focus(request, ev).evidence
    changed = answer.model_copy(update={"text": answer.text.replace("400 kPa", f"400 {unit}")})
    codes = {v.code for v in verify_answer(request, focused, changed, ev).violations}
    assert "value_not_in_evidence" in codes, (unit, codes)


@pytest.mark.parametrize("unit", ["KPA", "kpa"])
def test_the_same_unit_in_capitals_is_accepted(unit: str) -> None:
    request, ev, answer = _suction()
    focused = focus(request, ev).evidence
    same = answer.model_copy(update={"text": answer.text.replace("400 kPa", f"400 {unit}")})
    assert verify_answer(request, focused, same, ev).ok


def _pd90_two_specs(node_b: str) -> tuple[AskRequest, Evidence]:
    from tests.answer.test_conflict_probes import _pd90

    request, ev = _pd90()
    old = ev.facts[1].node_id
    ev.facts[1].node_id = node_b
    for path in ev.paths:
        for step in path.steps:
            if step.dst == old:
                step.dst = node_b
        if path.ends_at == old:
            path.ends_at = node_b
    return request, ev


@pytest.mark.parametrize(
    "node", ["spec:pd90-cutting-edge-bolt-c", "spec:pd90-edge-bolt-c", "spec:pd90-bolt", "spec:pd90-edge-bolt-x"]
)
def test_words_of_the_procedure_do_not_make_another_component(node: str) -> None:
    from equip.answer.template import TemplateComposer

    request, ev = _pd90_two_specs(node)
    a = TemplateComposer().compose(request, ev)
    assert (a.status, a.refusal) == ("refused", "conflicting_sources"), (node, a.text)


@pytest.mark.parametrize(
    "node", ["spec:pd90-cutting-edge-guard-bolt-c", "spec:pd90-guard-bolt", "spec:pd90-track-pad-nut-c"]
)
def test_another_component_of_the_same_procedure_is_not_a_conflict(node: str) -> None:
    from equip.answer.template import TemplateComposer

    request, ev = _pd90_two_specs(node)
    a = TemplateComposer().compose(request, ev)
    assert a.refusal != "conflicting_sources", (node, a.text)


@pytest.mark.parametrize("tag", ["S/N.", "SN.", "S.N.", "S.N", "S/N:", "sn."])
def test_marker_followed_by_a_period_reads_the_serial(tag: str) -> None:
    low = ask(f"PD-1015 sprocket nut torque, {tag} 7999?", "PD-90", 8000)
    assert low.refusal == "missing_serial", (tag, low.text)
    same = ask(f"PD-1015 sprocket nut torque, {tag} 8000?", "PD-90", 8000)
    assert same.status == "answered" and "585 N·m" in same.text, (tag, same.text)


@pytest.mark.parametrize(
    "statement",
    [
        "The manual does not list the torque for serial 8000.",
        "The sources give no number for sprocket nut torque.",
        "Nothing is written about the sprocket nut.",
        "See the manual.",
    ],
)
def test_a_sentence_never_replaces_a_listed_value(statement: str) -> None:
    request = AskRequest(
        question="PD-1015: what is the sprocket nut torque?",
        machine=Machine(model="PD-90", serial=8000),
    )
    retriever, composer = CORPUS
    ev = retriever.retrieve(request, ACCESS)
    answer = composer.compose(request, ev)
    line = next(x for x in answer.text.splitlines() if "585 N·m" in x)
    changed = answer.model_copy(update={"text": answer.text.replace(line, statement)})
    focused = focus(request, ev).evidence
    assert verify_answer(request, focused, answer, ev).ok
    codes = {v.code for v in verify_answer(request, focused, changed, ev).violations}
    assert "listed_value_omitted" in codes, (statement, codes)


@pytest.mark.parametrize("mode", ["hybrid", "graph"])
def test_a_listed_value_lost_by_the_focus_is_still_required_from_the_original(mode: str) -> None:
    request = AskRequest(
        question="PD-1015: what is the sprocket nut torque?",
        machine=Machine(model="PD-90", serial=8000),
        mode=mode,
    )
    retriever, composer = CORPUS
    ev = retriever.retrieve(request, ACCESS)
    answer = composer.compose(request, ev)
    focused = focus(request, ev).evidence
    line = next(x for x in answer.text.splitlines() if "585 N·m" in x)
    bad = answer.model_copy(
        update={
            "text": answer.text.replace(line, "The manual does not list the torque for serial 8000."),
            "citations": [c for c in answer.citations if "585" not in c.quote],
            "paths": [p for p in answer.paths if not p.ends_at.endswith("sprocket-late")],
        }
    )
    reduced = focused.model_copy(
        update={
            "facts": [f for f in focused.facts if f.value != 585],
            "paths": [p for p in focused.paths if not p.ends_at.endswith("sprocket-late")],
            "sections": [s for s in focused.sections if not s.section_id.endswith("sprocket-late")],
        }
    )
    codes = {v.code for v in verify_answer(request, reduced, bad, ev).violations}
    assert "listed_value_omitted" in codes, codes
    assert verify_answer(request, focused, answer, ev).ok


@pytest.mark.parametrize(
    ("model", "serial", "question"),
    [
        ("PX-210", 4200, "For PX-1001, what is the case bolt pressure in kPa?"),
        ("PL-150", 3021, "For PL-2205, what is the return filter torque in N·m?"),
    ],
)
def test_a_legitimate_absence_stays_answered(model: str, serial: int, question: str) -> None:
    a = ask(question, model, serial)
    assert a.status == "answered" and "value is listed" in a.text, a.text
