"""Render one complete development run and preserve its quality-gate exit status."""

import sys
from pathlib import Path

from evals.report import gate, render
from evals.results import Run


def main() -> None:
    directory = Path("artifacts/dev/latest").resolve()
    source = directory / "results.json"
    if not source.is_file():
        sys.exit("No development results in the latest attempt. Run make eval first.")
    run = Run.model_validate_json(source.read_bytes())
    if run.backend != "integrated" or run.split != "dev":
        sys.exit("Expected an integrated development run.")
    report = render(run)
    (directory / "report.md").write_text(report, encoding="utf-8")
    print(report, end="")
    if errors := gate(run):
        sys.exit("\n".join(errors))


if __name__ == "__main__":
    main()
