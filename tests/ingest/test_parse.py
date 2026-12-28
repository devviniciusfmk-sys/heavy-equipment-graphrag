"""Parser failures name the file and the line."""

from __future__ import annotations

from pathlib import Path

import pytest

from equip.ingest import ParseError, load_graph


def test_bad_table_line_names_file_and_line(tiny_data: Path) -> None:
    data = tiny_data
    path = data / "manuals" / "px210" / "service-b.md"
    lines = path.read_text(encoding="utf-8").splitlines()
    bad_line = 0
    for index, line in enumerate(lines):
        if line.startswith("| spec:swing-torque-before-5000 |"):
            lines[index] = "| this line does not match |"
            bad_line = index + 1
            break
    assert bad_line > 0
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    with pytest.raises(ParseError) as caught:
        load_graph(data)

    assert caught.value.line == bad_line
    assert caught.value.path.endswith("manuals/px210/service-b.md")
    assert "does not match" in str(caught.value)


def test_bad_catalog_line_names_the_line(tiny_data: Path) -> None:
    data = tiny_data
    path = data / "parts" / "catalog.csv"
    rows = path.read_text(encoding="utf-8").splitlines()
    rows[1] = "not,a,valid"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")

    with pytest.raises(ParseError) as caught:
        load_graph(data)

    assert caught.value.path == "parts/catalog.csv"
    assert caught.value.line == 2


def test_bad_field_line_names_the_line(tiny_data: Path) -> None:
    data = tiny_data
    path = data / "field" / "reports.jsonl"
    path.write_text(path.read_text(encoding="utf-8") + "this is not a report\n", encoding="utf-8")

    with pytest.raises(ParseError) as caught:
        load_graph(data)

    assert caught.value.path == "field/reports.jsonl"
    assert caught.value.line == 2


def test_unknown_block_fails(tiny_data: Path) -> None:
    data = tiny_data
    path = data / "manuals" / "px210" / "service-b.md"
    text = path.read_text(encoding="utf-8").replace(":::safety\n", ":::note\n", 1)
    path.write_text(text, encoding="utf-8")

    with pytest.raises(ParseError) as caught:
        load_graph(data)

    assert "block" in caught.value.message


def test_stray_table_line_fails(tiny_data: Path) -> None:
    data = tiny_data
    path = data / "manuals" / "px210" / "service-b.md"
    text = path.read_text(encoding="utf-8").replace(
        "Synthetic Pampa Ironworks text",
        "| stray |\nSynthetic Pampa Ironworks text",
        1,
    )
    path.write_text(text, encoding="utf-8")

    with pytest.raises(ParseError) as caught:
        load_graph(data)

    assert caught.value.path.endswith("service-b.md")
