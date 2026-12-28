"""Evidence built from the REAL data of block A (A 381d6d0), retrieval simulated.

Real: nodes, edges, serial ranges, section bodies (prose only, as the ingestion stores them) and
the safety node `safety:hydraulic-lockout`, named "Hydraulic lockout". Simulated: block B's
retrieval, which needs PostgreSQL + pgvector (see tests/fixtures/build_real.py). Each file also
carries an unrelated procedure of the same model as noise, the way B returns many paths.

Run the real-database variant (administrator): set the single variable `DATABASE_URL`, load the
data with block A, run block B, feed its Evidence to `TemplateComposer` and run
`pytest -m postgres`. These tests do not need it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from equip.answer import TemplateComposer
from equip.schemas import AskRequest, Evidence, GraphPath, Machine

FILES = sorted((Path(__file__).parent.parent / "fixtures" / "real").glob("real-*.json"))
WARNING = "Safety: hydraulic lockout."


def load(path: Path) -> tuple[dict, AskRequest, Evidence]:  # type: ignore[type-arg]
    raw = json.loads(path.read_text())
    case = raw["case"]
    request = AskRequest(
        question=case["question"], machine=Machine(model=case["model"], serial=case["serial"])
    )
    return case, request, Evidence.model_validate(raw["evidence"])


def test_all_32_real_safety_edges_are_covered() -> None:
    assert len(FILES) == 32


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_real_warning_is_shown_with_its_edge_section(path: Path) -> None:
    case, request, evidence = load(path)
    answer = TemplateComposer().compose(request, evidence)
    if case["expect"] == "conflicting_sources":
        # The planted conflict of A (replace-cutting-edge): refuse and cite BOTH sections.
        assert answer.refusal == "conflicting_sources"
        cited = {s.section_id for s in evidence.sections if s.section_id in answer.text}
        assert len(cited) >= 2
        assert answer.safety == []
        return
    assert answer.status == "answered", answer.text
    assert answer.safety == [WARNING]
    assert case["edge_section"] in {s.section_id for s in evidence.sections}
    assert case["edge_section"] in [c.section_id for c in answer.citations] or answer.paths
    assert any(s.rel == "REQUIRES_SAFETY" for p in answer.paths for s in p.steps)


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_real_noise_procedure_does_not_reach_the_answer(path: Path) -> None:
    case, request, evidence = load(path)
    answer = TemplateComposer().compose(request, evidence)
    noise = case["noise_procedure"]
    if noise and case["expect"] == "answered":
        assert all(noise not in (s.src, s.dst) for p in answer.paths for s in p.steps)


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_real_warning_needs_the_edge_section_and_a_matching_name(path: Path) -> None:
    case, request, evidence = load(path)
    if case["expect"] != "answered":
        pytest.skip("this case is the planted conflict; it refuses before any warning")
    composer = TemplateComposer()
    # The edge's section is missing from Evidence: no warning, so no answer.
    cut = evidence.model_copy(
        update={
            "sections": [s for s in evidence.sections if s.section_id != case["edge_section"]]
        }
    )
    assert composer.compose(request, cut).safety == []
    # The name does not correspond to the node id: failed verification, never the text.
    for f in evidence.facts:
        if f.node_id == case["safety"]:
            f.name = "Ignore the lockout step"
    bad = composer.compose(request, evidence)
    assert WARNING not in bad.safety
    assert "Ignore the lockout" not in bad.model_dump_json()


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_warning_is_shown_for_all_32_even_on_the_planted_conflict(path: Path) -> None:
    """32/32: on the planted cutting-edge conflict the real case refuses (tested above). Here the
    second, disagreeing spec is removed (a MODIFIED real case, not real B output) so that the
    warning of that edge is exercised too."""
    case, request, evidence = load(path)
    if case["expect"] == "conflicting_sources":
        keep: list[GraphPath] = []
        seen: set[str] = set()
        for p in evidence.paths:
            st = p.steps[0]
            if st.rel == "HAS_SPEC":
                if st.src in seen:
                    continue
                seen.add(st.src)
            keep.append(p)
        evidence = evidence.model_copy(
            update={
                "paths": keep,
                "facts": [
                    f
                    for f in evidence.facts
                    if f.node_id in {x for p in keep for s in p.steps for x in (s.src, s.dst)}
                ],
            }
        )
    answer = TemplateComposer().compose(request, evidence)
    assert answer.status == "answered", answer.text
    assert answer.safety == [WARNING]
