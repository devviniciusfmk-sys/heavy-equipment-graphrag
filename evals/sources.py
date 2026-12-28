"""Small read-only index of the documented manual format, independent of ingestion."""
import re
from dataclasses import dataclass
from pathlib import Path

from equip.schemas import Machine

RANGE = re.compile(r"\[(\d+),(\d*)\)")


def includes(interval: str, serial: int) -> bool:
    match = RANGE.fullmatch(interval)
    if match is None:
        raise ValueError(f"invalid serial range {interval!r}")
    start, stop = match.groups()
    return int(start) <= serial and (not stop or serial < int(stop))


def block(text: str, name: str) -> str:
    match = re.search(rf"^:::{name}\n(.*?)^:::$", text, re.MULTILINE | re.DOTALL)
    if match is None:
        raise ValueError(f"missing {name} block")
    return match[1]


def field(text: str, name: str) -> str:
    return next(line.removeprefix(name + ": ") for line in text.splitlines()
                if line.startswith(name + ": "))


@dataclass(frozen=True)
class Section:
    id: str
    access: str
    status: str
    ranges: tuple[tuple[str, str], ...]
    body: str

    def applies(self, machine: Machine) -> bool:
        return (self.status == "current" and self.access in {"public", "dealer"}
                and machine.serial is not None
                and any(model == machine.model and includes(span, machine.serial)
                        for model, span in self.ranges))

    def rows(self, serial: int | None) -> tuple[set[str], set[tuple[str, str]]]:
        """Return addressable facts and directed document links for this serial."""
        values: set[str] = set()
        links: set[tuple[str, str]] = set()
        for kind, table in re.findall(r"^:::(\w+)\n(.*?)^:::$", self.body, re.MULTILINE | re.DOTALL):
            if not table.startswith("|"):
                continue
            for line in table.splitlines()[1:]:
                cells = [cell.strip() for cell in line.strip("|").split("|")]
                node, label = cells[:2]
                if kind in {"torque", "pressure"}:
                    if serial is not None and not includes(cells[5], serial):
                        continue
                    values.add(f"{cells[3]} {cells[4]}")
                    links.add((cells[6], node))
                elif kind in {"fault", "symptom", "cause", "procedure", "parts"}:
                    links.update((node, other) for other in cells[2:] if other != "-")
                values.update((label, node))
                if kind == "parts":
                    values.add(node.removeprefix("part:"))
        return values, links


def read_manuals(data: Path) -> dict[str, Section]:
    sections = {}
    for path in sorted((data / "manuals").rglob("*.md")):
        header, *parts = re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
        for body in parts:
            meta = block(body, "meta")
            key = field(meta, "id")
            if key in sections:
                raise ValueError(f"{path}: duplicate section {key}")
            applies = tuple(tuple(line.split()) for line in block(body, "applies").splitlines())
            sections[key] = Section(key, field(header, "access"), field(meta, "status"),
                                    tuple((model, span) for model, span in applies), body)
    if not sections:
        raise ValueError(f"no manual sections under {data}/manuals")
    return sections
