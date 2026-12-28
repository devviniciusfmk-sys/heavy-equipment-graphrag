"""Smoke check that the frozen contract imports."""

from equip.schemas import CONTRACT_VERSION


def test_contract_version() -> None:
    assert CONTRACT_VERSION == "1"
