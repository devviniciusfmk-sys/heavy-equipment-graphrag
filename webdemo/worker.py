"""Start or stop the pinned local source worker in its own checkout."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

# Release configuration: change this one line when accepting a new worker.
COMMIT, FAMILY = "05dfbc5b107a4daec601a44b3ca537bdf333bfce", "m061"
CLIENT_HEADER = f"X-{FAMILY.capitalize()}-Client-IP"


def worker_command(root: Path, action: str) -> list[str]:
    def git(*args: str) -> str:
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

    if action not in ("start", "stop") or git("rev-parse", "HEAD") != COMMIT:
        raise ValueError("Check the worker revision and action")
    if action == "start" and git("status", "--porcelain"):
        raise ValueError("Use a clean worker checkout")
    suffix = "-stop" if action == "stop" else ""
    script = root / "scripts" / f"{FAMILY}-api{suffix}"
    return [sys.executable, "-I", "-B", str(script)]


def configure_worker() -> None:
    """The site is the only trusted peer on the private worker loopback."""
    prefix = "M061_I" if FAMILY == "m061" else "WORKSHOP"
    os.environ[f"{prefix}_EXTRA_ROUTES"] = "0"
    os.environ[f"{prefix}_MODE"] = "proxy"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "stop"))
    parser.add_argument("checkout", type=Path)
    options = parser.parse_args()
    root = options.checkout.resolve(strict=True)
    command = worker_command(root, options.action)
    configure_worker()
    os.chdir(root)
    os.execv(command[0], command)


if __name__ == "__main__":
    main()
