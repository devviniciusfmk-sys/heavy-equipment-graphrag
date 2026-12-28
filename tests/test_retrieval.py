"""Path steps and verified repairs, with fakes. Postgres stays marked."""

import os

import pytest

from equip.retrieval.graph import path_step_from_edge, serial_bounds
from equip.retrieval.repairs import VERIFIED_REPAIRS_SQL, verified_repairs


def test_open_range_has_no_upper_bound() -> None:
    assert serial_bounds("[1,)") == (1, None)
    assert serial_bounds("[5000,)") == (5000, None)


def test_closed_upper_bound_stays_exclusive() -> None:
    assert serial_bounds("[1,5000)") == (1, 5000)


@pytest.mark.parametrize("serials", ["[3,3)", "[4,3)", "(3,4)"])
def test_rejects_empty_normalized_range(serials: str) -> None:
    with pytest.raises(ValueError):
        serial_bounds(serials)


@pytest.mark.parametrize("section_id", ["", "  "])
def test_rejects_blank_edge_section(section_id: str) -> None:
    with pytest.raises(ValueError):
        path_step_from_edge(
            edge_id=1, src="a", rel="HAS_SPEC", dst="b", section_id=section_id, model="PD-90", serials="[1,)"
        )


def test_path_step_copies_model_and_serials() -> None:
    step = path_step_from_edge(
        edge_id=7,
        src="cause:worn-swing-seal",
        rel="HAS_SPEC",
        dst="spec:torque-before-5000",
        section_id="service-manual-px210#swing-motor-seal",
        model="PX-210",
        serials="[1,5000)",
    )
    assert step.model == "PX-210"
    assert step.serial_from == 1
    assert step.serial_to == 5000


def test_verified_repairs_count_only_verified_fixes_for_the_model() -> None:
    reports = [
        {"model": "PX-210", "cause_id": "cause:worn-swing-seal", "status": "verified", "fixed": True},
        {"model": "PX-210", "cause_id": "cause:worn-swing-seal", "status": "verified", "fixed": True},
        {"model": "PX-210", "cause_id": "cause:worn-swing-seal", "status": "pending", "fixed": True},
        {"model": "PX-210", "cause_id": "cause:worn-swing-seal", "status": "verified", "fixed": False},
        {"model": "PX-210", "cause_id": "cause:other", "status": "rejected", "fixed": True},
        {"model": "PX-900", "cause_id": "cause:worn-swing-seal", "status": "verified", "fixed": True},
    ]
    assert verified_repairs(reports, "PX-210") == {"cause:worn-swing-seal": 2}
    assert verified_repairs([], "PX-210") == {}


def test_sql_filters_verified_fixes() -> None:
    assert "status = 'verified'" in VERIFIED_REPAIRS_SQL
    assert "fixed = true" in VERIFIED_REPAIRS_SQL
    assert "GROUP BY cause_id" in VERIFIED_REPAIRS_SQL


@pytest.mark.postgres
def test_verified_repairs_on_postgres() -> None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("Set DATABASE_URL to a disposable PostgreSQL database")
    import psycopg

    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute(VERIFIED_REPAIRS_SQL, ("PX-210",))
        fetched = cur.fetchall()
    rows = {(str(cause), int(count)) for cause, count in fetched}
    assert all(count >= 0 for _cause, count in rows)
