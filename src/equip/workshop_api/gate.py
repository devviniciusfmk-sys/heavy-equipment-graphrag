"""Daily admission control for one process. The question is never stored."""

from __future__ import annotations

import json
import os
import stat
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from equip.workshop_api.limits import DAY_ZONE, DEFAULT_LIMITS, Limits
from equip.workshop_api.state import state_dir

Clock = Callable[[], float]
DayClock = Callable[[], str]
OVERFLOW = "__overflow__"
_USE_PRIVATE = object()


def today_brt() -> str:
    return datetime.now(ZoneInfo(DAY_ZONE)).date().isoformat()


@dataclass
class Admission:
    """One admitted request. ``release`` is safe to call twice."""

    gate: Gate
    error: str | None = None
    started: float = 0.0
    _open: bool = False

    def release(self) -> None:
        if self._open:
            self._open = False
            self.gate.release()

    def budget(self) -> float:
        # Leave up to 25 ms of the application deadline for scheduling and serialization.
        limit = self.gate.limits.deadline_s
        return limit - min(0.025, limit * 0.02) - (self.gate.clock() - self.started)


class Gate:
    """BRT day counters. At most two requests run; the next one is busy."""

    def __init__(
        self,
        limits: Limits = DEFAULT_LIMITS,
        clock: Clock | None = None,
        day_clock: DayClock | None = None,
        path: Path | None | object = _USE_PRIVATE,
    ) -> None:
        self.limits = limits
        self._clock = clock or time.monotonic
        self._day_clock = day_clock or today_brt
        if path is _USE_PRIVATE:
            path = state_dir() / "quota.json"
        self.path = path if isinstance(path, Path) else None
        self._lock = threading.Lock()
        self._slots = threading.Lock()
        self._inflight = 0
        self._day = ""
        self._total = 0
        self._visitors: dict[str, int] = {}
        self._closed = False
        self._load()

    def clock(self) -> float:
        return self._clock()

    def charge(self, visitor: str) -> str | None:
        """Count one attempt, including a later rejection. Return a quota code or None.

        A visitor or the total that is already at the cap is rejected and the integers
        do not grow.
        """
        with self._lock:
            self._roll()
            if self._closed:
                return "source_unavailable"
            if self._total >= self.limits.aggregate:
                return "daily_total_limit"
            key = self._bucket(visitor)
            if self._visitors.get(key, 0) >= self.limits.per_visitor:
                return "daily_visitor_limit"
            self._total += 1
            self._visitors[key] = self._visitors.get(key, 0) + 1
            if not self._save():
                self._undo(key)
                return "source_unavailable"
            return None

    def admit(self, visitor: str) -> Admission:
        """Synchronous caller. Keep the slot while late storage finishes."""
        ticket = self.try_acquire()
        if not ticket.error:
            try:
                ticket.error = self.run(ticket, lambda: self.charge(visitor))
            except (OSError, ValueError, RuntimeError, MemoryError, LookupError, TypeError):
                ticket.error = "source_unavailable"
            if ticket.error:
                ticket.release()
        return ticket

    def try_acquire(self) -> Admission:
        """Admit immediately or return busy. There is no waiter queue."""
        now = self._clock()
        with self._slots:
            if self._inflight >= self.limits.max_in_flight:
                return Admission(self, "busy", now)
            self._inflight += 1
            ticket = Admission(self, None, now)
            ticket._open = True
            return ticket

    def release(self) -> None:
        with self._slots:
            if self._inflight > 0:
                self._inflight -= 1

    def run[T](self, admission: Admission, work: Callable[[], T]) -> T | str:
        """Run ``work`` until the deadline. A late thread releases the slot once."""
        budget = admission.budget()
        if budget <= 0:
            admission.release()
            return "deadline_exceeded"
        results: list[T] = []
        errors: list[Exception] = []

        def target() -> None:
            try:
                results.append(work())
            except (
                LookupError,
                OSError,
                ValueError,
                RuntimeError,
                ArithmeticError,
                TypeError,
                MemoryError,
                AttributeError,
                ImportError,
            ) as exc:
                errors.append(exc)

        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        thread.join(max(0.0, admission.budget()))
        if thread.is_alive():
            admission._open = False

            def reap() -> None:
                thread.join()
                self.release()

            threading.Thread(target=reap, daemon=True).start()
            return "deadline_exceeded"
        if admission.budget() <= 0:
            return "deadline_exceeded"
        if errors:
            raise errors[0]
        if not results:
            raise RuntimeError("Worker did not finish")
        return results[0]

    def _bucket(self, visitor: str) -> str:
        if visitor in self._visitors or len(self._visitors) < self.limits.max_visitors:
            return visitor
        return OVERFLOW

    def _roll(self) -> None:
        today = self._day_clock()
        if today != self._day:
            self._day = today
            self._total = 0
            self._visitors = {}
            self._closed = False

    def _load(self) -> None:
        self._day = self._day_clock()
        self._total = 0
        self._visitors = {}
        if self.path is None:
            return
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return
        except OSError:
            self._closed = True
            return
        try:
            with os.fdopen(fd, "rb") as stream:
                self._check_file(fd)
                raw = stream.read(65537)
                if len(raw) > 65536:
                    raise ValueError

            def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
                result = dict(pairs)
                if len(result) != len(pairs):
                    raise ValueError
                return result

            data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
            day = data["day"]
            if date.fromisoformat(day).isoformat() != day or day > self._day:
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            self._closed = True
            return
        if type(data) is not dict or set(data) != {"day", "total", "visitors"}:
            self._closed = True
            return
        if data["day"] != self._day:
            return
        total = data["total"]
        visitors = data["visitors"]
        if (
            type(total) is not int
            or isinstance(total, bool)
            or not 0 <= total <= self.limits.aggregate
            or type(visitors) is not dict
        ):
            self._closed = True
            return
        clean: dict[str, int] = {}
        for key, count in visitors.items():
            if (
                type(key) is not str
                or type(count) is not int
                or isinstance(count, bool)
                or not 1 <= count <= self.limits.per_visitor
                or not 0 < len(key) <= 64
            ):
                self._closed = True
                return
            clean[key] = count
        if sum(clean.values()) != total or len(clean) > self.limits.max_visitors:
            self._closed = True
            return
        self._total = total
        self._visitors = clean

    def _undo(self, key: str) -> None:
        self._total = max(0, self._total - 1)
        count = self._visitors.get(key, 0) - 1
        if count <= 0:
            self._visitors.pop(key, None)
        else:
            self._visitors[key] = count

    @staticmethod
    def _check_file(fd: int) -> None:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
        ):
            raise OSError

    def _save(self) -> bool:
        if self.path is None:
            return True
        payload = {"day": self._day, "total": self._total, "visitors": self._visitors}
        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        temporary = self.path.with_name(self.path.name + ".tmp")
        try:
            flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
            fd = os.open(temporary, flags, 0o600)
            with os.fdopen(fd, "wb") as stream:
                self._check_file(fd)
                stream.write(raw)
                stream.truncate()
                stream.flush()
                os.fsync(fd)
            os.replace(temporary, self.path)
        except OSError:
            self._closed = True
            return False
        return True
