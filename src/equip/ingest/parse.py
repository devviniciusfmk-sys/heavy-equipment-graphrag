"""Deterministic readers for the manuals, the catalog, and the field notes."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import cast

from equip.ingest.errors import ParseError
from equip.ingest.model import MODELS, Document, FieldReport, SpecProps

_DOC_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_SECTION_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
_REVIEWED_AT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")
_KINDS = {
    "fault": "fault_code",
    "symptom": "symptom",
    "cause": "cause",
    "component": "component",
    "procedure": "procedure",
    "tool": "tool",
    "spec": "spec",
    "part": "part",
    "safety": "safety",
}
_ID_PATTERNS = {
    "fault": re.compile(r"^fault:E[0-9]{2}$"),
    "symptom": re.compile(r"^symptom:[a-z0-9]+(?:-[a-z0-9]+)*$"),
    "cause": re.compile(r"^cause:[a-z0-9]+(?:-[a-z0-9]+)*$"),
    "component": re.compile(r"^component:[a-z0-9]+(?:-[a-z0-9]+)*$"),
    "procedure": re.compile(r"^procedure:[a-z0-9]+(?:-[a-z0-9]+)*$"),
    "tool": re.compile(r"^tool:[a-z0-9]+(?:-[a-z0-9]+)*$"),
    "spec": re.compile(r"^spec:[a-z0-9]+(?:-[a-z0-9]+)*$"),
    "part": re.compile(r"^part:(?:PX|PL|PD)-[0-9]{4}(?:-[A-Z])?$"),
    "safety": re.compile(r"^safety:[a-z0-9]+(?:-[a-z0-9]+)*$"),
}
_UNIT = re.compile(r"^[A-Za-z][A-Za-z0-9·./+-]{0,15}$")
_QUANTITY = re.compile(r"^[a-z][a-z-]{0,20}$")
_BLOCKS = {
    "fault": ("fault", ["id", "name", "indicates"]),
    "symptom": ("symptom", ["id", "name", "indicates"]),
    "cause": ("cause", ["id", "name", "located_in", "fixed_by"]),
    "component": ("component", ["id", "name"]),
    "procedure": ("procedure", ["id", "name", "requires_tool", "uses_part", "requires_safety"]),
    "torque": ("spec", ["id", "name", "quantity", "value", "unit", "serials", "procedure"]),
    "pressure": ("spec", ["id", "name", "quantity", "value", "unit", "serials", "procedure"]),
    "tools": ("tool", ["id", "name"]),
    "parts": ("part", ["id", "name", "superseded_by"]),
    "safety": ("safety", ["id", "name"]),
}
_FRONT_KEYS = ("id", "kind", "title", "revision", "effective", "access")
_DOC_KINDS = ("service_manual", "parts_catalog", "service_bulletin", "field_report")
_ACCESS = ("public", "dealer", "internal")
_REPORT_KEYS = (
    "id",
    "model",
    "serial",
    "symptom_id",
    "cause_id",
    "procedure_id",
    "fixed",
    "note",
    "status",
    "reviewed_by",
    "reviewed_at",
)
SYNTHETIC_NOTICE = "> Synthetic Pampa Ironworks data. Do not use these values on a real machine."
_CATALOG_HEADER = "part_id,name,superseded_by,model"


@dataclass
class NodeSeed:
    id: str
    kind: str
    name: str
    spec: SpecProps | None
    path: str
    line: int


@dataclass
class EdgeSeed:
    src: str
    rel: str
    dst: str
    model: str
    serials: str
    section_id: str
    path: str
    line: int


@dataclass
class PartRow:
    id: str
    name: str
    superseded_by: str | None
    model: str
    path: str
    line: int
    section_id: str
    serials: str


@dataclass
class ManualDraft:
    document: Document
    sections: list[tuple[str, str, str, str, tuple[str, ...]]] = field(default_factory=list)
    nodes: list[NodeSeed] = field(default_factory=list)
    edges: list[EdgeSeed] = field(default_factory=list)
    parts: list[PartRow] = field(default_factory=list)


@dataclass
class Parsed:
    manuals: list[ManualDraft]
    catalog_parts: list[PartRow]
    reports: list[FieldReport]
    planned_conflict: tuple[str, str]


def load_parsed(data_dir: Path) -> Parsed:
    """Read every allowed file. A bad line raises ParseError."""
    root = data_dir.resolve()
    if not root.is_dir():
        raise ParseError(str(data_dir), 1, "data directory is missing")
    _reject_unexpected(root)
    manuals = [_parse_manual(path, _rel(root, path)) for path in _manual_paths(root)]
    if not manuals:
        raise ParseError("manuals", 1, "no manual files")
    catalog_path = root / "parts" / "catalog.csv"
    reports_path = root / "field" / "reports.jsonl"
    planned_path = root / "planned_conflict.json"
    return Parsed(
        manuals=manuals,
        catalog_parts=_parse_catalog(_read(catalog_path, "parts/catalog.csv"), "parts/catalog.csv"),
        reports=_parse_reports(_read(reports_path, "field/reports.jsonl"), "field/reports.jsonl"),
        planned_conflict=_parse_planned(
            _read(planned_path, "planned_conflict.json"), "planned_conflict.json"
        ),
    )


def _reject_unexpected(root: Path) -> None:
    allowed = {"FORMAT.md", "planned_conflict.json", "manuals", "parts", "field"}
    for child in sorted(root.iterdir(), key=lambda item: item.name):
        if child.name not in allowed:
            raise ParseError(child.name, 1, "unexpected file")
    manual_root = root / "manuals"
    if not manual_root.is_dir():
        raise ParseError("manuals", 1, "manuals directory is missing")
    for path in sorted(manual_root.rglob("*")):
        if path.is_dir():
            continue
        if path.suffix != ".md":
            raise ParseError(_rel(root, path), 1, "unexpected file")
    parts = root / "parts"
    if not parts.is_dir() or sorted(item.name for item in parts.iterdir()) != ["catalog.csv"]:
        raise ParseError("parts", 1, "parts directory does not match catalog.csv")
    field_dir = root / "field"
    if not field_dir.is_dir() or sorted(item.name for item in field_dir.iterdir()) != ["reports.jsonl"]:
        raise ParseError("field", 1, "field directory does not match reports.jsonl")


def _manual_paths(root: Path) -> list[Path]:
    return sorted((root / "manuals").rglob("*.md"))


def _rel(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root).as_posix()


def _read(path: Path, label: str) -> str:
    if not path.is_file():
        raise ParseError(label, 1, "file is missing")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeError as exc:
        raise ParseError(label, 1, "file is not utf-8") from exc
    if "\x00" in text:
        raise ParseError(label, 1, "line does not match")
    return text


def _lines(text: str) -> list[str]:
    text = text.removesuffix("\n")
    if text == "":
        return []
    return text.split("\n")


def _parse_manual(path: Path, label: str) -> ManualDraft:
    rows = _lines(_read(path, label))
    if not rows or rows[0] != "---":
        raise ParseError(label, 1, "document does not start with front matter")
    close = _find_close(rows, label)
    document = _front_matter(rows[1:close], label)
    draft = ManualDraft(document=document)
    start = close + 1
    while start < len(rows) and not rows[start]:
        start += 1
    if start < len(rows) and rows[start] == SYNTHETIC_NOTICE:
        start += 1
    _parse_sections(rows, start, label, document.id, draft)
    if not draft.sections:
        raise ParseError(label, close + 1, "document has no section")
    return draft


def _find_close(rows: list[str], label: str) -> int:
    for index in range(1, len(rows)):
        if rows[index] == "---":
            return index
    raise ParseError(label, 1, "front matter does not close")


def _front_matter(rows: list[str], label: str) -> Document:
    if len(rows) != len(_FRONT_KEYS):
        raise ParseError(label, 2, "front matter does not match")
    values: dict[str, str] = {}
    for offset, key in enumerate(_FRONT_KEYS):
        line_no = offset + 2
        prefix = f"{key}: "
        line = rows[offset]
        if not line.startswith(prefix) or line == prefix:
            raise ParseError(label, line_no, "front matter does not match")
        values[key] = line[len(prefix) :]
    doc_id = values["id"]
    if _DOC_ID.fullmatch(doc_id) is None:
        raise ParseError(label, 2, "line does not match: id")
    if values["kind"] not in _DOC_KINDS or values["kind"] == "parts_catalog":
        raise ParseError(label, 3, "line does not match: kind")
    if values["kind"] == "field_report":
        raise ParseError(label, 3, "line does not match: kind")
    _plain(values["title"], label, 4, 160)
    if re.fullmatch(r"[A-Za-z0-9.-]+", values["revision"]) is None:
        raise ParseError(label, 5, "line does not match: revision")
    _iso_date(values["effective"], label, 6)
    if values["access"] not in _ACCESS:
        raise ParseError(label, 7, "line does not match: access")
    return Document(
        id=doc_id,
        kind=values["kind"],
        title=values["title"],
        revision=values["revision"],
        effective=values["effective"],
        access=values["access"],
    )


def _parse_sections(
    rows: list[str], start: int, label: str, doc_id: str, draft: ManualDraft
) -> None:
    index = start
    while index < len(rows):
        while index < len(rows) and rows[index] == "":
            index += 1
        if index >= len(rows):
            return
        line_no = index + 1
        if not rows[index].startswith("## "):
            raise ParseError(label, line_no, "line does not match a section heading")
        heading = rows[index][3:].strip()
        _plain(heading, label, line_no, 120)
        index += 1
        chunk_at = index
        while index < len(rows) and not rows[index].startswith("## "):
            index += 1
        _parse_chunk(rows, chunk_at, index, label, doc_id, heading, line_no, draft)


def _parse_chunk(
    rows: list[str],
    start: int,
    end: int,
    label: str,
    doc_id: str,
    heading: str,
    heading_line: int,
    draft: ManualDraft,
) -> None:
    index = start
    while index < end and rows[index] == "":
        index += 1
    if index >= end or rows[index] != ":::meta":
        raise ParseError(label, heading_line, "section meta is missing")
    meta_lines, index = _take_block(rows, index, end, label)
    section_id, status, models = _parse_meta(meta_lines, label, doc_id)
    body_lines: list[str] = []
    seen = {"meta"}
    applies: tuple[str, str] | None = None
    tables: list[tuple[str, list[tuple[int, list[str]]]]] = []
    while index < end:
        line = rows[index]
        line_no = index + 1
        if line == "":
            body_lines.append("")
            index += 1
            continue
        if line.startswith(":::"):
            name = _block_name(line, label, line_no)
            if name in seen:
                raise ParseError(label, line_no, "block is repeated")
            seen.add(name)
            interior, index = _take_block(rows, index, end, label)
            if name == "applies":
                applies = _parse_applies(interior, label, models)
            elif name == "meta":
                raise ParseError(label, line_no, "block is repeated")
            else:
                tables.append((name, _parse_table(name, interior, label)))
            continue
        if line.startswith("|"):
            raise ParseError(label, line_no, "line does not match")
        body_lines.append(line)
        index += 1
    if applies is None:
        raise ParseError(label, heading_line, "section applies is missing")
    body = "\n".join(body_lines).strip()
    if len(body) < 40:
        raise ParseError(label, heading_line, "section body is empty")
    model, serials = applies
    draft.sections.append((section_id, heading, body, status, models))
    for name, table_rows in tables:
        _emit_table(name, table_rows, label, section_id, model, serials, draft)


def _take_block(rows: list[str], index: int, end: int, label: str) -> tuple[list[tuple[int, str]], int]:
    index += 1
    interior: list[tuple[int, str]] = []
    while index < end:
        if rows[index] == ":::":
            return interior, index + 1
        interior.append((index + 1, rows[index]))
        index += 1
    raise ParseError(label, index, "block does not close")


def _block_name(line: str, label: str, line_no: int) -> str:
    if not line.startswith(":::") or " " in line:
        raise ParseError(label, line_no, "line does not match a block")
    name = line[3:]
    if name not in _BLOCKS and name not in {"meta", "applies"}:
        raise ParseError(label, line_no, "line does not match a block")
    return name


def _parse_meta(
    rows: list[tuple[int, str]], label: str, doc_id: str
) -> tuple[str, str, tuple[str, ...]]:
    if len(rows) != 3:
        line_no = rows[0][0] if rows else 1
        raise ParseError(label, line_no, "section meta does not match")
    id_line, status_line, models_line = rows
    id_match = re.fullmatch(r"id: ([a-z0-9-]+#[a-z0-9-]+)", id_line[1])
    if id_match is None:
        raise ParseError(label, id_line[0], "line does not match: id")
    section_id = id_match.group(1)
    left, _, slug = section_id.partition("#")
    if left != doc_id or _SECTION_SLUG.fullmatch(slug) is None:
        raise ParseError(label, id_line[0], "line does not match: id")
    status_match = re.fullmatch(r"status: (current|superseded)", status_line[1])
    if status_match is None:
        raise ParseError(label, status_line[0], "line does not match: status")
    models_match = re.fullmatch(r"models: (PX-210|PL-150|PD-90)", models_line[1])
    if models_match is None:
        raise ParseError(label, models_line[0], "line does not match: models")
    return section_id, status_match.group(1), (models_match.group(1),)


def _parse_applies(
    rows: list[tuple[int, str]], label: str, models: tuple[str, ...]
) -> tuple[str, str]:
    if len(rows) != 1:
        line_no = rows[0][0] if rows else 1
        raise ParseError(label, line_no, "line does not match: applies")
    line_no, text = rows[0]
    match = re.fullmatch(r"(PX-210|PL-150|PD-90) (\[[0-9]+,[0-9]*\))", text)
    if match is None:
        raise ParseError(label, line_no, "line does not match: applies")
    model = match.group(1)
    if model not in models:
        raise ParseError(label, line_no, "line does not match: applies")
    return model, _range(match.group(2), label, line_no)


def _parse_table(
    name: str, rows: list[tuple[int, str]], label: str
) -> list[tuple[int, list[str]]]:
    kind_header = _BLOCKS[name][1]
    if len(rows) < 2:
        line_no = rows[0][0] if rows else 1
        raise ParseError(label, line_no, "table has no data row")
    header = _split_row(rows[0][1], label, rows[0][0])
    if header != kind_header:
        raise ParseError(label, rows[0][0], "header does not match")
    parsed: list[tuple[int, list[str]]] = []
    for line_no, text in rows[1:]:
        cells = _split_row(text, label, line_no)
        if len(cells) != len(kind_header) or any(cell == "" for cell in cells):
            raise ParseError(label, line_no, "line does not match the table")
        parsed.append((line_no, cells))
    return parsed


def _split_row(text: str, label: str, line_no: int) -> list[str]:
    if not text.startswith("|") or not text.endswith("|") or "||" in text:
        raise ParseError(label, line_no, "line does not match the table")
    return [cell.strip() for cell in text[1:-1].split("|")]


def _emit_table(
    name: str,
    rows: list[tuple[int, list[str]]],
    label: str,
    section_id: str,
    model: str,
    serials: str,
    draft: ManualDraft,
) -> None:
    prefix, _header = _BLOCKS[name]
    for line_no, cells in rows:
        if name in {"fault", "symptom"}:
            node_id, node_name, indicates = cells
            _define(draft, prefix, node_id, node_name, None, label, line_no)
            _ref(indicates, "cause", label, line_no)
            _edge(draft, node_id, "INDICATES", indicates, model, serials, section_id, label, line_no)
        elif name == "cause":
            node_id, node_name, located, fixed = cells
            _define(draft, prefix, node_id, node_name, None, label, line_no)
            _ref(located, "component", label, line_no)
            _ref(fixed, "procedure", label, line_no)
            _edge(draft, node_id, "LOCATED_IN", located, model, serials, section_id, label, line_no)
            _edge(draft, node_id, "FIXED_BY", fixed, model, serials, section_id, label, line_no)
        elif name in {"component", "tools", "safety"}:
            node_id, node_name = cells
            _define(draft, prefix, node_id, node_name, None, label, line_no)
        elif name == "procedure":
            node_id, node_name, tool, part, safety = cells
            _define(draft, prefix, node_id, node_name, None, label, line_no)
            _ref(tool, "tool", label, line_no)
            _ref(part, "part", label, line_no)
            _ref(safety, "safety", label, line_no)
            _edge(draft, node_id, "REQUIRES_TOOL", tool, model, serials, section_id, label, line_no)
            _edge(draft, node_id, "USES_PART", part, model, serials, section_id, label, line_no)
            _edge(
                draft, node_id, "REQUIRES_SAFETY", safety, model, serials, section_id, label, line_no
            )
        elif name in {"torque", "pressure"}:
            node_id, node_name, quantity, raw_value, unit, raw_range, procedure = cells
            if (name == "torque" and quantity != "torque") or (
                name == "pressure" and quantity != "pressure"
            ):
                raise ParseError(label, line_no, "line does not match: quantity")
            spec = SpecProps(
                quantity=_token(quantity, _QUANTITY, label, line_no, "quantity"),
                value=_whole(raw_value, label, line_no),
                unit=_token(unit, _UNIT, label, line_no, "unit"),
            )
            _define(draft, "spec", node_id, node_name, spec, label, line_no)
            _ref(procedure, "procedure", label, line_no)
            spec_range = _range(raw_range, label, line_no)
            _edge(draft, procedure, "HAS_SPEC", node_id, model, spec_range, section_id, label, line_no)
        elif name == "parts":
            node_id, node_name, successor = cells
            _define(draft, "part", node_id, node_name, None, label, line_no)
            superseded = _successor(successor, label, line_no)
            draft.parts.append(
                PartRow(
                    id=node_id,
                    name=node_name,
                    superseded_by=superseded,
                    model=model,
                    path=label,
                    line=line_no,
                    section_id=section_id,
                    serials=serials,
                )
            )
            if superseded is not None:
                _edge(
                    draft,
                    node_id,
                    "SUPERSEDED_BY",
                    superseded,
                    model,
                    serials,
                    section_id,
                    label,
                    line_no,
                )
        else:
            raise ParseError(label, line_no, "line does not match a block")


def _define(
    draft: ManualDraft,
    prefix: str,
    node_id: str,
    node_name: str,
    spec: SpecProps | None,
    label: str,
    line_no: int,
) -> None:
    _ref(node_id, prefix, label, line_no)
    _plain(node_name, label, line_no, 120)
    draft.nodes.append(NodeSeed(node_id, _KINDS[prefix], node_name, spec, label, line_no))


def _ref(node_id: str, prefix: str, label: str, line_no: int) -> None:
    if _ID_PATTERNS[prefix].fullmatch(node_id) is None:
        raise ParseError(label, line_no, f"line does not match: {prefix}")


def _successor(value: str, label: str, line_no: int) -> str | None:
    if value == "-":
        return None
    _ref(value, "part", label, line_no)
    return value


def _edge(
    draft: ManualDraft,
    src: str,
    rel: str,
    dst: str,
    model: str,
    serials: str,
    section_id: str,
    label: str,
    line_no: int,
) -> None:
    draft.edges.append(EdgeSeed(src, rel, dst, model, serials, section_id, label, line_no))


def _parse_catalog(text: str, label: str) -> list[PartRow]:
    rows = _lines(text)
    if not rows or rows[0] != _CATALOG_HEADER:
        raise ParseError(label, 1, "header does not match")
    if len(rows) < 2:
        raise ParseError(label, 1, "catalog has no data row")
    parsed: list[PartRow] = []
    seen: set[str] = set()
    for offset, line in enumerate(rows[1:], start=2):
        cells = line.split(",")
        if len(cells) != 4 or any(cell.strip() == "" or cell != cell.strip() for cell in cells):
            raise ParseError(label, offset, "line does not match the table")
        part_id, name, successor, model = cells
        _ref(part_id, "part", label, offset)
        _plain(name, label, offset, 120)
        if part_id in seen:
            raise ParseError(label, offset, "part is repeated")
        seen.add(part_id)
        if model not in MODELS or part_id[5:7] != model[:2]:
            raise ParseError(label, offset, "part id prefix does not match the catalog model")
        parsed.append(
            PartRow(
                id=part_id,
                name=name,
                superseded_by=_successor(successor, label, offset),
                model=model,
                path=label,
                line=offset,
                section_id="parts-catalog#index",
                serials="[1,)",
            )
        )
    return parsed


def _parse_reports(text: str, label: str) -> list[FieldReport]:
    rows = _lines(text)
    if not rows:
        raise ParseError(label, 1, "field reports are missing")
    reports: list[FieldReport] = []
    seen: set[str] = set()
    for offset, line in enumerate(rows, start=1):
        if line == "" or not line.startswith("{") or not line.endswith("}"):
            raise ParseError(label, offset, "line does not match a field report")
        try:
            raw = cast(object, json.loads(line))
        except json.JSONDecodeError as exc:
            raise ParseError(label, offset, "line does not match a field report") from exc
        reports.append(_one_report(raw, label, offset, seen))
    return reports


def _one_report(raw: object, label: str, line_no: int, seen: set[str]) -> FieldReport:
    if not isinstance(raw, dict):
        raise ParseError(label, line_no, "line does not match a field report")
    payload = cast(dict[object, object], raw)
    keys = tuple(payload.keys())
    if keys != _REPORT_KEYS or any(not isinstance(key, str) for key in keys):
        raise ParseError(label, line_no, "line does not match a field report")
    report_id = _str_field(payload, "id", label, line_no)
    if _UUID.fullmatch(report_id) is None:
        raise ParseError(label, line_no, "line does not match: id")
    if report_id in seen:
        raise ParseError(label, line_no, "field report is repeated")
    seen.add(report_id)
    model = _str_field(payload, "model", label, line_no)
    if model not in MODELS:
        raise ParseError(label, line_no, "line does not match: model")
    serial = payload["serial"]
    if isinstance(serial, bool) or not isinstance(serial, int) or not 1 <= serial <= 2_000_000_000:
        raise ParseError(label, line_no, "line does not match: serial")
    symptom = _str_field(payload, "symptom_id", label, line_no)
    cause = _str_field(payload, "cause_id", label, line_no)
    procedure = _str_field(payload, "procedure_id", label, line_no)
    _ref(symptom, "symptom", label, line_no)
    _ref(cause, "cause", label, line_no)
    _ref(procedure, "procedure", label, line_no)
    fixed = payload["fixed"]
    if not isinstance(fixed, bool):
        raise ParseError(label, line_no, "line does not match: fixed")
    note = _str_field(payload, "note", label, line_no)
    if not 1 <= len(note) <= 1000 or any(ord(char) < 32 for char in note):
        raise ParseError(label, line_no, "line does not match: note")
    status = _str_field(payload, "status", label, line_no)
    if status not in {"pending", "verified", "rejected"}:
        raise ParseError(label, line_no, "line does not match: status")
    reviewed_by, reviewed_at = _review_fields(payload, status, label, line_no)
    return FieldReport(
        id=report_id,
        model=model,
        serial=serial,
        symptom_id=symptom,
        cause_id=cause,
        procedure_id=procedure,
        fixed=fixed,
        note=note,
        status=status,
        reviewed_by=reviewed_by,
        reviewed_at=reviewed_at,
    )


def _review_fields(
    payload: dict[object, object], status: str, label: str, line_no: int
) -> tuple[str | None, str | None]:
    reviewed_by = payload["reviewed_by"]
    reviewed_at = payload["reviewed_at"]
    if status == "pending":
        if reviewed_by is not None or reviewed_at is not None:
            raise ParseError(label, line_no, "line does not match: status")
        return None, None
    if not isinstance(reviewed_by, str) or re.fullmatch(r"[a-z0-9-]+", reviewed_by) is None:
        raise ParseError(label, line_no, "line does not match: reviewed_by")
    if not isinstance(reviewed_at, str) or _REVIEWED_AT.fullmatch(reviewed_at) is None:
        raise ParseError(label, line_no, "line does not match: reviewed_at")
    try:
        parsed = datetime.fromisoformat(reviewed_at)
    except ValueError as exc:
        raise ParseError(label, line_no, "line does not match: reviewed_at") from exc
    if parsed.tzinfo is None:
        raise ParseError(label, line_no, "line does not match: reviewed_at")
    return reviewed_by, reviewed_at


def _parse_planned(text: str, label: str) -> tuple[str, str]:
    try:
        raw = cast(object, json.loads(text))
    except json.JSONDecodeError as exc:
        raise ParseError(label, 1, "planned conflict does not match") from exc
    if not isinstance(raw, dict):
        raise ParseError(label, 1, "planned conflict does not match")
    payload = cast(dict[object, object], raw)
    if tuple(payload.keys()) != ("sections",):
        raise ParseError(label, 1, "planned conflict does not match")
    sections = payload["sections"]
    if not isinstance(sections, list) or len(cast(list[object], sections)) != 2:
        raise ParseError(label, 1, "planned conflict does not match")
    items = cast(list[object], sections)
    if not all(isinstance(item, str) for item in items):
        raise ParseError(label, 1, "planned conflict does not match")
    left = cast(str, items[0])
    right = cast(str, items[1])
    if left == right or "#" not in left or "#" not in right:
        raise ParseError(label, 1, "planned conflict does not match")
    return (left, right)


def _str_field(payload: dict[object, object], key: str, label: str, line_no: int) -> str:
    value = payload[key]
    if not isinstance(value, str):
        raise ParseError(label, line_no, f"line does not match: {key}")
    return value


def _plain(value: str, label: str, line_no: int, limit: int) -> None:
    if not 1 <= len(value) <= limit or "|" in value or any(ord(char) < 32 for char in value):
        raise ParseError(label, line_no, "line does not match: name")


def _token(value: str, pattern: re.Pattern[str], label: str, line_no: int, field_name: str) -> str:
    if pattern.fullmatch(value) is None:
        raise ParseError(label, line_no, f"line does not match: {field_name}")
    return value


def _whole(value: str, label: str, line_no: int) -> int:
    if re.fullmatch(r"[1-9][0-9]{0,8}", value) is None:
        raise ParseError(label, line_no, "line does not match: value")
    return int(value)


def _range(value: str, label: str, line_no: int) -> str:
    match = re.fullmatch(r"\[([0-9]+),([0-9]*)\)", value)
    if match is None:
        raise ParseError(label, line_no, "line does not match: serials")
    lo_text, hi_text = match.group(1), match.group(2)
    if lo_text != str(int(lo_text)) or (hi_text != "" and hi_text != str(int(hi_text))):
        raise ParseError(label, line_no, "line does not match: serials")
    lo = int(lo_text)
    if lo < 1:
        raise ParseError(label, line_no, "line does not match: serials")
    if hi_text == "":
        return f"[{lo},)"
    hi = int(hi_text)
    if hi <= lo:
        raise ParseError(label, line_no, "line does not match: serials")
    return f"[{lo},{hi})"


def _iso_date(value: str, label: str, line_no: int) -> None:
    if _DATE.fullmatch(value) is None:
        raise ParseError(label, line_no, "line does not match: effective")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ParseError(label, line_no, "line does not match: effective") from exc
