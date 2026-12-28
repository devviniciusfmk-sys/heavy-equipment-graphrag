"""Validate the corpus and optionally synchronize it to a database."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import psycopg

from equip.ingest.build import load_graph
from equip.ingest.checks import check_graph, check_prose
from equip.ingest.coverage import check_coverage
from equip.ingest.errors import ParseError
from equip.ingest.postgres import PostgresStore


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, nargs="?", default=root / "data")
    parser.add_argument("--write-postgres", action="store_true", help="load using DATABASE_URL")
    args = parser.parse_args(argv[1:])
    try:
        graph = load_graph(args.data)
    except ParseError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    problems = check_graph(graph) + check_coverage(graph) + check_prose(graph)
    if problems:
        for item in problems:
            print(item, file=sys.stderr)
        return 1
    if args.write_postgres:
        dsn = os.environ.get("DATABASE_URL")
        if not dsn:
            print("Set DATABASE_URL for --write-postgres.", file=sys.stderr)
            return 1
        try:
            with psycopg.connect(dsn) as connection:
                PostgresStore(connection).replace_with(graph)
        except (psycopg.Error, ValueError) as exc:
            print(f"PostgreSQL load failed ({type(exc).__name__}).", file=sys.stderr)
            return 1
    print(
        f"ok documents={len(graph.documents)} sections={len(graph.sections)} "
        f"nodes={len(graph.nodes)} edges={len(graph.edges)} reports={len(graph.field_reports)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
