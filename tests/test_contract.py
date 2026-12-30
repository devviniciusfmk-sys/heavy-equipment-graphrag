"""Smoke check that the contract imports."""

from equip.schemas import CONTRACT_VERSION, Evidence, Machine, PathStep


def test_contract_version() -> None:
    assert CONTRACT_VERSION == "3"


def test_path_step_and_evidence_v2() -> None:
    step = PathStep(
        edge_id=1,
        src="fault:E42",
        rel="INDICATES",
        dst="cause:worn-swing-seal",
        section_id="service-manual-px210#swing-motor-seal",
        model="PX-210",
        serial_from=1,
    )
    assert step.serial_to is None

    evidence = Evidence(
        route="diagnose",
        machine=Machine(model="PX-210", serial=4200),
        sections=[],
        paths=[],
        facts=[],
        truncated=False,
    )
    assert evidence.verified_repairs == {}
