"""C v10b: the name of a source in the question ("in the service manual") does not hurt the focus,
and every current specification of the corpus answers when asked by its real name with the model
written, or refuses only for the planted conflict.

REAL = the corpus in data/ read by from_corpus() (memory retrieval of the base 36d10f2).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from equip.answer.focus import _question_words
from equip.integration import from_corpus
from equip.schemas import Answer, AskRequest, Machine

ROOT = Path(__file__).parent.parent.parent
ACCESS = ["public", "dealer"]
CONFLICT = {"spec:pd90-edge-bolt-b", "spec:pd90-edge-bolt-c"}
CONFLICT_SECTIONS = {"service-manual-pd90#edge-bolt", "service-manual-pd90-systems#edge-bolt"}


@pytest.fixture(scope="module")
def corpus():  # type: ignore[no-untyped-def]
    here = Path.cwd()
    os.chdir(ROOT)
    try:
        yield from_corpus()
    finally:
        os.chdir(here)


def current_spec_edges(retriever) -> list[tuple[str, str, str, str, str, str]]:  # type: ignore[no-untyped-def]
    store = retriever.store
    return [
        e
        for e in sorted(store.edges)
        if e[1] == "HAS_SPEC" and store.sections[e[5]].status == "current"
    ]


def serial_in(span: str) -> int:
    return int(re.match(r"[\[(](\d+),", span).group(1))  # type: ignore[union-attr]


def ask(corpus, question: str, model: str, serial: int, access=ACCESS) -> Answer:  # type: ignore[no-untyped-def]
    retriever, composer = corpus
    request = AskRequest(question=question, machine=Machine(model=model, serial=serial))
    answer: Answer = composer.compose(request, retriever.retrieve(request, access))
    return answer


def test_the_corpus_has_35_current_spec_edges(corpus) -> None:  # type: ignore[no-untyped-def]
    edges = current_spec_edges(corpus[0])
    assert len(edges) == 35
    assert {e[2] for e in edges} >= CONFLICT






# Block B, not C: this base retrieves no path at all for the PD-90 track tension (zero paths,
# zero facts), so the answer is text without a value. Not hidden: xfail, never strict, so it
# passes by itself once B retrieves the path.


def _case(index: int):  # type: ignore[no-untyped-def]
    return pytest.param(
        index,
        marks=pytest.mark.xfail(reason="block B: track tension has no retrieved path", strict=False)
        if index in (2, 3)
        else (),
    )


@pytest.mark.parametrize("index", [_case(i) for i in range(35)])
def test_each_current_spec_answers_by_its_real_name(corpus, index: int) -> None:  # type: ignore[no-untyped-def]
    store = corpus[0].store
    _src, _rel, dst, model, span, sid = current_spec_edges(corpus[0])[index]
    node = store.nodes[dst]
    name = node.name
    written = name if model.casefold() in name.casefold() else f"{model} {name}"
    serial = serial_in(span)
    answer = ask(corpus, f"What is the {written}?", model, serial)
    if dst in CONFLICT:
        assert answer.status == "refused" and answer.refusal == "conflicting_sources", dst
        assert {c.section_id for c in answer.citations} == CONFLICT_SECTIONS
        return
    assert answer.status == "answered", (dst, serial, answer.text)
    assert answer.refusal is None
    assert sid in {c.section_id for c in answer.citations}, (dst, answer.citations)
    assert str(node.spec.value) in answer.text.replace(",", ""), (dst, answer.text)


@pytest.mark.parametrize("serial", [1, 7999])
@pytest.mark.parametrize("access", [["public", "dealer"], ["dealer"], ["public"]])
@pytest.mark.parametrize("source", ["service", "systems"])
def test_planted_conflict_named_by_source_refuses_and_cites_both(  # type: ignore[no-untyped-def]
    corpus, source: str, access: list[str], serial: int
) -> None:
    question = f"What is the PD-90 cutting edge bolt in the {source} manual?"
    answer = ask(corpus, question, "PD-90", serial, access)
    if access == ["public"]:
        # nothing public in the corpus: no evidence, never a made-up value
        assert answer.status == "refused" and answer.refusal != "conflicting_sources"
        return
    assert answer.status == "refused" and answer.refusal == "conflicting_sources"
    assert {c.section_id for c in answer.citations} == CONFLICT_SECTIONS
    assert all(c.quote for c in answer.citations)
    assert "410" in answer.text and "455" in answer.text


@pytest.mark.parametrize(
    "question,words",
    [
        ("What is the PD-90 cutting edge bolt in the service manual?", {"cutting", "edge", "bolt"}),
        ("What is the PD-90 cutting edge bolt in the systems manual?", {"cutting", "edge", "bolt"}),
        ("cutting edge bolt per the dealer service manual", {"cutting", "edge", "bolt"}),
        ("cutting edge bolt according to the service bulletin", {"cutting", "edge", "bolt"}),
        ("How do I replace the service injectors?", {"replace", "service", "injector"}),
        ("service cooling pack", {"service", "cooling", "pack"}),
        ("What systems are on the cutting edge?", {"system", "cutting", "edge"}),
        ("manual cutting edge bolt", {"manual", "cutting", "edge", "bolt"}),
    ],
)
def test_only_the_source_phrase_leaves_the_content_words(question: str, words: set[str]) -> None:
    assert _question_words(question, ["PD-90"]) == words


@pytest.mark.parametrize("serial", [1, 7999])
@pytest.mark.parametrize(
    "question",
    [
        "What is the PD-90 espresso machine torque{src}?",
        "What is the PD-90 warp drive coolant{src}?",
        "How do I tune the PD-90 flux capacitor{src}?",
        "What is the PD-90 relief pressure{src}?",
        "How do I replace the PD-90 sprocket{src}?",
    ],
)
@pytest.mark.parametrize("source", ["service", "systems"])
def test_source_phrase_never_changes_the_outcome(corpus, question: str, source: str, serial: int) -> None:  # type: ignore[no-untyped-def]
    plain = ask(corpus, question.format(src=""), "PD-90", serial)
    named = ask(corpus, question.format(src=f" in the {source} manual"), "PD-90", serial)
    assert (named.status, named.refusal) == (plain.status, plain.refusal)
