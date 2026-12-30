"""The CLI names the serial when the number is past the 32-bit ceiling."""

import pytest
from typer.testing import CliRunner

from equip import cli

QUESTION = "What is the swing motor seal torque?"


def test_cli_serial_above_the_ceiling_names_the_serial(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EQUIP_TOKEN", raising=False)
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("TERM", "dumb")
    monkeypatch.setenv("COLUMNS", "200")
    runner = CliRunner()
    base = ["ask", QUESTION, "--model", "PX-210", "--serial"]
    over = runner.invoke(cli.app, [*base, "2147483648"], color=False)
    text = over.output
    assert over.exit_code != 0
    assert "3 to 500" not in text
    assert "Invalid value for '--serial'" in text
    assert "2147483647" in text
    ceiling = runner.invoke(cli.app, [*base, "2147483647"], color=False)
    accepted = ceiling.output
    assert "Set EQUIP_TOKEN for the service." in accepted
    assert "Invalid value for '--serial'" not in accepted
