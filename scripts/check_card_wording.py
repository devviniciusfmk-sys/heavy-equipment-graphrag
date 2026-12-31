"""Audit published card wording against a private transcript, without echoing any text."""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from equip.workshop_api.cards import DETAILS, TEXT, card_links
from equip.workshop_sources._sources import sections

WIDTH = 8


def words(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return re.findall(r"[^\W_]+", normalized, flags=re.UNICODE)


def windows(text: str) -> Iterator[tuple[str, ...]]:
    tokens = words(text)
    for i in range(len(tokens) - WIDTH + 1):
        yield tuple(tokens[i : i + WIDTH])


def audit(transcript: str) -> dict[str, object]:
    rows = sections()
    blocks = re.findall(r"```text\s*\n(.*?)\n```", transcript, re.DOTALL)
    if not blocks:
        blocks = transcript.split("\f")
    phrases = {group for block in blocks for group in windows(block)}
    if not phrases:
        raise ValueError("Empty or insufficient reference")
    hits = []
    for row in rows:
        key = row["section_id"]
        fields = {"summary": row["summary"]}
        for lang, pt in (("en", False), ("pt", True)):
            title = DETAILS[key][0] if pt else row["title"]
            fields[lang] = title + " " + TEXT[key][int(pt)]
            for n, (_, label) in enumerate(card_links(key, pt)):
                fields[f"{lang}.label.{n}"] = label
        for field, value in fields.items():
            matches = sum(window in phrases for window in windows(value))
            if matches:
                hits.append({"id": key, "field": field, "matching_windows": matches})
    return {"cards": len(rows), "blocks": len(blocks), "width": WIDTH, "matches": hits}


def main() -> int:
    if len(sys.argv) != 2:
        print("Pass one private UTF-8 transcript outside this checkout.", file=sys.stderr)
        return 2
    source = Path(sys.argv[1]).resolve()
    if source.is_relative_to(ROOT) or not source.is_file():
        return 2
    try:
        report = audit(source.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return 2
    print(json.dumps(report, sort_keys=True))
    return 1 if report["matches"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
