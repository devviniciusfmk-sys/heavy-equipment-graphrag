"""Public retrieval behavior on synthetic examples from block B."""

import os

import pytest

from equip.retrieval import PostgresRetriever
from equip.retrieval.engine import Node, Snapshot, retrieve
from equip.retrieval.fuse import fuse
from equip.retrieval.graph import walk
from equip.retrieval.normalize import matches
from equip.schemas import AskRequest, Machine, PathStep, SectionHit


def section(key: str) -> SectionHit:
    return SectionHit(
        section_id=key,
        heading="Noisy pump",
        body="Inspect the pump mounting.",
        score=0,
        found_by=[],
    )


def edge(src: str, dst: str, idx: int) -> PathStep:
    return PathStep(
        edge_id=idx,
        src=src,
        rel="INDICATES",
        dst=dst,
        model="PL-150",
        section_id="manual",
        serial_from=1,
    )


def test_cycle_and_budget() -> None:
    edges = [edge("a", "b", 1), edge("b", "a", 2), edge("b", "c", 3)]
    paths, truncated = walk(["a"], edges, 3)
    assert not truncated and [[s.dst for s in p] for p in paths] == [["b"], ["b", "c"]]
    paths, truncated = walk(["a"], edges, 2)
    assert truncated and len(paths) == 1


def test_rank_fusion_permissions_and_provenance() -> None:
    sections = {k: section(k) for k in ("single", "both")}
    hits = fuse(sections, ["single", "both"], ["secret", "both", "both"])
    assert [h.section_id for h in hits] == ["both", "single"]
    assert hits[0].found_by == ["keyword", "vector"]
    assert not sections["both"].found_by


def test_section_seeds_only_in_hybrid() -> None:
    req = AskRequest(question="Why is the pump noisy?", machine=Machine(model="PL-150", serial=3))
    data = Snapshot(
        sections={"manual": section("manual")},
        edges=[edge("s", "c", 1)],
        nodes={
            "s": Node("symptom", "Knock", (), None, None),
            "c": Node("cause", "Wear", (), None, None),
        },
        repairs={"c": 2, "hidden": 5},
    )
    ev = retrieve(req, data, 200)
    assert ev.paths and ev.verified_repairs == {"c": 2}
    assert ev.sections[0].found_by == ["keyword", "graph"]
    assert not retrieve(req.model_copy(update={"mode": "text"}), data, 200).paths
    assert not retrieve(req.model_copy(update={"mode": "graph"}), data, 200).sections


def test_alias_and_identifiers() -> None:
    assert matches("Check px7731b", ("PX-7731-B",))
    assert not matches("Check px7731bc", ("PX-7731-B",))
    assert matches("check slow swing", ("Slow swing",))


@pytest.mark.postgres
@pytest.mark.parametrize(("serial", "value"), [(4999, 210), (5000, 245), (5001, 245)])
def test_admin_mini_scope(serial: int, value: int) -> None:
    """Admin provides a database initialized with migrations and mini.sql."""
    dsn = os.environ.get("EQUIP_DATABASE_URL")
    if not dsn:
        pytest.skip("requires the admin mini database")
    req = AskRequest(question="Fault E42 torque?", machine=Machine(model="PX-210", serial=serial))
    engine = PostgresRetriever(dsn)
    assert {
        f.value for f in engine.retrieve(req, ["dealer", "public"]).facts if f.kind == "spec"
    } == {value}
    assert not engine.retrieve(req, []).sections
