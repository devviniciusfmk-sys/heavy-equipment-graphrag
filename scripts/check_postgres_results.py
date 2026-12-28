"""Reject an empty or incomplete PostgreSQL test run in CI."""

import sys
from pathlib import Path
from xml.etree import ElementTree


def main(report: Path) -> None:
    cases = ElementTree.parse(report).findall(".//testcase")
    if not cases or any(
        case.find(tag) is not None for case in cases for tag in ("skipped", "failure", "error")
    ):
        raise SystemExit("Expected at least one PostgreSQL test and a pass for every case.")
    print(f"{len(cases)} PostgreSQL tests passed.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
