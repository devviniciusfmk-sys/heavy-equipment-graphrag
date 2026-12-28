"""Validate the document-backed evaluation keys from a source checkout."""
import argparse
import sys
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / "src"))
    from evals.caseset import CASE_DIR
    from evals.keys import check

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=root / "data")
    parser.add_argument("--cases", type=Path, default=CASE_DIR)
    args = parser.parse_args()
    print(f"{check(args.data, args.cases)} case keys checked against {args.data}")


if __name__ == "__main__":
    main()
