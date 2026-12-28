"""Render a saved integrated evaluation and refresh the two README summaries."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from evals.report import gate, macro_recall, ratio, render
from evals.results import MODES, Run

START = "<!-- eval-results:start -->"
END = "<!-- eval-results:end -->"
DEFAULT_INPUT = "artifacts/dev/latest/results.json"


def summary(run: Run, *, portuguese: bool) -> str:
    if portuguese:
        headings = {"test": "Resultado principal · teste reservado", "dev": "Desenvolvimento"}
        method = "Apenas os casos de desenvolvimento foram usados nos ajustes. Os casos de teste ficaram reservados."
        pending = "O JSON contém apenas resultados de desenvolvimento. A medição do teste está pendente."
        header = "| Modo | Acertos | Recall@5 | Valor de máquina errada | Recusas corretas | Recusas indevidas |"
        names = ("Texto", "Grafo", "Híbrido")
    else:
        headings = {"test": "Primary result · held-out test", "dev": "Development"}
        method = "Development cases were used for tuning. The test cases were held out from tuning."
        pending = "This JSON contains development results only. The held-out measurement is pending."
        header = "| Mode | Correct | Recall@5 | Wrong-machine value | Correct refusals | Undue refusals |"
        names = ("Text", "Graph", "Hybrid")

    lines = [method, "", f"Commit `{run.commit}`"]
    for split in ("test", "dev"):
        rows = [obs.grade for obs in run.observations if obs.grade.split == split]
        lines.extend(["", f"### {headings[split]} (`{split}`)", ""])
        if not rows:
            lines.append(pending)
            continue
        lines.extend([header, "|---|---:|---:|---:|---:|---:|"])
        for mode, name in zip(MODES, names, strict=True):
            grades = [row for row in rows if row.mode == mode]
            recall = macro_recall(grades)
            score = "n/a" if recall is None else f"{float(recall):.3f}"
            metrics = (
                name, ratio([g.correct for g in grades]), score, ratio([bool(g.forbidden) for g in grades]),
                ratio([g.refusal_ok for g in grades if g.should_refuse]),
                ratio([g.refused for g in grades if not g.should_refuse]),
            )
            lines.append("| " + " | ".join(metrics) + " |")
    return "\n".join(lines)


def with_summary(path: Path, table: str) -> bytes:
    # Match whole lines and preserve every byte outside the marked region.
    lines = path.read_bytes().splitlines(keepends=True)
    markers = [line.rstrip(b"\r\n") for line in lines]
    start, end = START.encode(), END.encode()
    if markers.count(start) != 1 or markers.count(end) != 1 or markers.index(start) >= markers.index(end):
        raise ValueError(f"{path}: expected one ordered pair of {START} and {END} markers")
    first, last = markers.index(start), markers.index(end)
    newline = b"\r\n" if lines[first].endswith(b"\r\n") else b"\n"
    block = newline + table.encode().replace(b"\n", newline) + newline * 2
    return b"".join(lines[:first + 1]) + block + b"".join(lines[last:])


def refresh_readmes(run: Run) -> None:
    # Stage both languages first: a bad marker or a full disk keeps both originals.
    targets = (Path("README.md"), Path("README.pt-BR.md"))
    with TemporaryDirectory(dir=".") as temp:
        for path in targets:
            content = with_summary(path, summary(run, portuguese=path.name == "README.pt-BR.md"))
            if path.read_bytes() != content:
                staged = Path(temp) / path
                staged.write_bytes(content)
                staged.chmod(path.stat().st_mode)
        for staged in Path(temp).iterdir():
            staged.replace(staged.name)


def main() -> None:
    source = Path(os.environ.get("REPORT_JSON", DEFAULT_INPUT)).resolve()
    if not source.is_file():
        sys.exit(f"No saved results at {source}. Run make eval or set REPORT_JSON.")
    if source.name == "report.md" or source in {
        Path(name).resolve() for name in ("README.md", "README.pt-BR.md")
    }:
        sys.exit("The input must be separate from the generated documents.")
    run = Run.model_validate_json(source.read_bytes())
    if run.backend != "integrated" or run.split not in {"dev", "all"}:
        sys.exit("Expected an integrated dev or all run.")

    details = render(run)
    title, _, body = details.partition("\n")
    report = f"{title}\n\n{summary(run, portuguese=False)}\n\n## Run details across the supplied observations\n{body}"
    source.with_name("report.md").write_text(report, encoding="utf-8")
    print(report, end="")
    refresh_readmes(run)
    if errors := gate(run):
        sys.exit("\n".join(errors))


if __name__ == "__main__":
    main()
