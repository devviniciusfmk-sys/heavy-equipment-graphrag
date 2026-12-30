"""Compare first-section text extraction with verified graph and hybrid answers."""
import argparse
import hashlib
import importlib
import itertools
import json
import os
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter_ns

from equip.schemas import Answer, AskRequest, Composer, EvalCase, Evidence, Mode, Retriever

from .caseset import CASE_DIR, load_cases
from .graders import grade
from .results import MODES, Observation, Run
from .text_baseline import EvaluationComposer

ACCESS = ["public", "dealer"]
CONFIRMATION = "needs_lockout_confirmation"


def needs_confirmation(answer: Answer) -> bool:
    """The refusal reason selects the one retry. Status stays answered or refused."""
    return answer.refusal == CONFIRMATION


def _template(answer: Answer, *, timed: bool) -> Answer:
    if answer.composer != "template":
        raise ValueError("unexpected composer" if timed else "phase one requires a template composer")
    return answer


def respond(
    request: AskRequest, retriever: Retriever, composer: Composer, *, timed: bool = False,
) -> tuple[Evidence, Answer, Evidence, Answer, bool]:
    """Return the first call and, only for a lockout confirmation, the one retry."""
    evidence = retriever.retrieve(request, ACCESS)
    answer = _template(composer.compose(request, evidence), timed=timed)
    if not needs_confirmation(answer):
        return evidence, answer, evidence, answer, False
    confirmed = request.model_copy(update={"lockout_confirmed": True})
    second_evidence = retriever.retrieve(confirmed, ACCESS)
    second = _template(composer.compose(confirmed, second_evidence), timed=timed)
    return evidence, answer, second_evidence, second, True


def ask(case: EvalCase, mode: Mode, retriever: Retriever, composer: Composer) -> Observation:
    request = AskRequest(question=case.question, machine=case.machine, mode=mode)
    evidence, answer, second_evidence, second, retried = respond(request, retriever, composer)
    first = grade(case, mode, evidence, answer)
    if retried:
        after, after_answer = grade(case, mode, second_evidence, second), second
    else:
        after, after_answer = first.model_copy(), answer.model_copy()
    return Observation(
        grade=first, ranked_sections=[s.section_id for s in evidence.sections[:5]], answer=answer,
        confirmed_grade=after, confirmed_answer=after_answer, retried=retried,
    )


def benchmark(cases: list[EvalCase], retriever: Retriever, composer: Composer) -> dict[Mode, list[float]]:
    samples: dict[Mode, list[float]] = {mode: [] for mode in MODES}
    # Rotate the first mode each cycle to distribute the effect of warmed caches.
    for index, case in enumerate(itertools.islice(itertools.cycle(cases), 200)):
        for offset in range(len(MODES)):
            mode = MODES[(index + offset) % len(MODES)]
            request = AskRequest(question=case.question, machine=case.machine, mode=mode)
            start = perf_counter_ns()
            respond(request, retriever, composer, timed=True)
            samples[mode].append((perf_counter_ns() - start) / 1_000_000)
    return samples


def reserve_round(directory: Path, number: int, split: str, commit: str, timestamp: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    if not 1 <= number <= 3:
        raise ValueError("at most three held-out rounds")
    if number > 1 and not (directory / f"round-{number-1}.json").is_file():
        raise ValueError("reserve held-out rounds in order")
    with (directory / f"round-{number}.json").open("x", encoding="utf-8") as handle:
        json.dump({"round": number, "split": split, "commit": commit, "started": timestamp}, handle)


def machine_description() -> str:
    cpu = platform.processor() or platform.machine()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for line in cpuinfo.read_text().splitlines():
            if line.partition(":")[0].strip() in {"model name", "Hardware"}:
                cpu = line.partition(":")[2].strip()
                break
    return f"{platform.system()} {platform.release()} {platform.machine()}, {cpu}, {os.cpu_count()} logical CPUs"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factory", help="local module:function returning (Retriever, verified Composer)")
    parser.add_argument("--split", choices=("dev", "test", "all"), default="dev")
    parser.add_argument("--cases", type=Path, default=CASE_DIR)
    parser.add_argument("--round", type=int)
    parser.add_argument("--rounds-dir", type=Path, default=Path("evals/rounds"))
    parser.add_argument("--benchmark", action="store_true", help="200 dev requests per mode")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--baseline", type=Path, help="integrated JSON with matching cases and split")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a new output path")
    if (args.split != "dev") != (args.round is not None):
        parser.error("a held-out run requires --round, and a dev run must omit it")
    if not args.factory and (args.split != "dev" or args.benchmark or args.baseline):
        parser.error("fixtures are for dev wiring only")
    composer: Composer
    if args.factory:
        module, separator, name = args.factory.partition(":")
        if not separator:
            parser.error("--factory must be module:function")
        retriever, verified = getattr(importlib.import_module(module), name)()
        composer = EvaluationComposer(verified)
    else:
        from .fixture import EmptyRetriever, RefusingComposer
        retriever, composer = EmptyRetriever(), RefusingComposer()

    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    now = datetime.now(UTC).isoformat()
    if args.round is not None:
        reserve_round(args.rounds_dir, args.round, args.split, commit, now)
    cases = load_cases(args.split, args.cases)
    encoded = json.dumps([c.model_dump() for c in cases], sort_keys=True).encode()
    run = Run(backend="integrated" if args.factory else "fixture", split=args.split,
              text_policy="first_section" if args.factory else "verified",
              factory=args.factory, timestamp=now, commit=commit, cases_sha256=hashlib.sha256(encoded).hexdigest(),
              round=args.round, machine=machine_description(),
              observations=[ask(case, mode, retriever, composer) for case in cases for mode in MODES])
    if args.benchmark:
        run.latency_ms = benchmark(load_cases("dev", args.cases), retriever, composer)
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write(run.model_dump_json(indent=2) + "\n")
    from .report import gate
    baseline = Run.model_validate_json(args.baseline.read_bytes()) if args.baseline else None
    failures = gate(run, baseline)
    if failures:
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
