"""Linux process identity, advisory lock and memory ceiling."""

import fcntl
import json
import os
import resource
import select
import signal
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from equip.workshop_api.limits import MEMORY_CEILING_BYTES
from equip.workshop_api.state import state_dir

_SCRIPT = Path(__file__).resolve().parents[3] / "scripts/workshop-api"


def apply_memory_ceiling() -> int:
    current = resource.getrlimit(resource.RLIMIT_AS)
    cap = min([MEMORY_CEILING_BYTES] + [n for n in current if n != resource.RLIM_INFINITY])
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    if resource.getrlimit(resource.RLIMIT_AS) != (cap, cap):
        raise OSError("Memory ceiling unavailable")
    return cap


def _identity(pid: int) -> dict[str, object]:
    proc = Path("/proc") / str(pid)
    raw = (proc / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
    args = raw[1:]
    while args and args[0] in (b"-I", b"-B", b"-IB"):
        args.pop(0)
    if len(args) != 1 or proc.stat().st_uid != os.getuid():
        raise OSError
    script = Path(os.fsdecode(args[0]))
    if not script.is_absolute():
        script = proc / "cwd" / script
    if script.resolve(strict=True) != _SCRIPT or not os.path.samefile(
        proc / "exe", "/proc/self/exe"
    ):
        raise OSError
    start = int((proc / "stat").read_bytes().rsplit(b")", 1)[1].split()[19])
    return {"uid": os.getuid(), "pid": pid, "start": start, "cmd": [a.hex() for a in raw]}


def _safe_fd(fd: int) -> None:
    st = os.fstat(fd)
    if (
        st.st_uid != os.getuid()
        or not stat.S_ISREG(st.st_mode)
        or st.st_nlink != 1
        or stat.S_IMODE(st.st_mode) != 0o600
    ):
        raise OSError


@contextmanager
def record_process() -> Iterator[None]:
    path = state_dir() / "process.json"
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, "r+b") as stream:
        _safe_fd(fd)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        stream.write(json.dumps(_identity(os.getpid())).encode("ascii"))
        stream.truncate()
        stream.flush()
        yield


def _holds_lock(pid: int, fd: int) -> bool:
    """Match the recorded Linux flock owner and the exact file, not just a busy lock."""
    info = os.fstat(fd)
    for entry in (Path("/proc") / str(pid) / "fdinfo").iterdir():
        try:
            lines = entry.read_text(encoding="ascii").splitlines()
        except FileNotFoundError:
            continue
        for line in lines:
            fields = line.split()
            if (
                len(fields) == 9
                and fields[0] == "lock:"
                and fields[2:6] == ["FLOCK", "ADVISORY", "WRITE", str(pid)]
                and fields[7:] == ["0", "EOF"]
            ):
                major, minor, inode = fields[6].split(":")
                if (int(major, 16), int(minor, 16), int(inode)) == (
                    os.major(info.st_dev),
                    os.minor(info.st_dev),
                    info.st_ino,
                ):
                    return True
    return False


def stop_recorded() -> int:
    try:
        fd = os.open(state_dir() / "process.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            _safe_fd(fd)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return 1  # Nobody holds the service lock.
            except BlockingIOError:
                pass
            record = json.loads(stream.read(8192))
            pid = record["pid"]
            if type(pid) is not int or pid <= 1 or pid == os.getpid():
                return 1
            target = os.pidfd_open(pid)
            try:
                if _identity(pid) != record or not _holds_lock(pid, fd):
                    return 1
                signal.pidfd_send_signal(target, signal.SIGTERM)
                poll = select.poll()
                poll.register(target, select.POLLIN)
                return 0 if any(flags & select.POLLIN for _, flags in poll.poll(5000)) else 1
            finally:
                os.close(target)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError):
        return 1
