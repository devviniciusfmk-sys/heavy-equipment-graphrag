"""Print corpus counts, or the first problems on stdout's error stream."""

from __future__ import annotations

import sys
from pathlib import Path

from equip.ingest.build import load_graph
from equip.ingest.checks import check_graph
from equip.ingest.errors import ParseError


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[3]
    data = Path(argv[1]) if len(argv) > 1 else root / "data"
    try:
        graph = load_graph(data)
    except ParseError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    problems = check_graph(graph)
    if problems:
        for item in problems:
            print(item, file=sys.stderr)
        return 1
    print(
        f"ok documents={len(graph.documents)} sections={len(graph.sections)} "
        f"nodes={len(graph.nodes)} edges={len(graph.edges)} reports={len(graph.field_reports)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
