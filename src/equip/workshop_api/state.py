"""Private state. Never change permissions of an existing directory."""

import os
import stat
from pathlib import Path


def state_dir() -> Path:
    requested = os.environ.get("WORKSHOP_STATE")
    path = Path(requested) if requested else Path.home() / ".local/share/workshop-api"
    if (
        not path.is_absolute()
        or path.resolve() != path
        or path == Path("/")
        or path in {Path("/tmp"), Path("/var/tmp"), Path.home()}
        or path.is_relative_to(Path(__file__).resolve().parents[3])
    ):
        raise OSError("Invalid state directory")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise OSError("Unsafe state directory")
    return path
