"""Real local quota files, kernel locks, no service or signals."""

import asyncio
import fcntl
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from equip.workshop_api.gate import Gate
from equip.workshop_api.limits import Limits
from equip.workshop_api.process import _holds_lock
from tests.test_workshop_runtime import build, post


class Storage(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp(prefix="workshop-"))
        self.path = self.folder / "quota.json"
        self.day = "2026-12-31"

    def gate(self) -> Gate:
        return Gate(path=self.path, day_clock=lambda: self.day)

    def write(self, raw: bytes) -> None:
        self.path.write_bytes(raw)
        self.path.chmod(0o600)

    async def test_broken_counter_fails_closed(self) -> None:
        for raw in (
            b"\xff",
            b"[",
            b"[]",
            b"{}",
            b'{"day":"2026-12-31","total":1,"visitors":{}}',
            b'{"day":"2026-12-31","total":0,"total":0,"visitors":{}}',
            b'{"day":null,"total":0,"visitors":{}}',
        ):
            self.write(raw)
            self.assertEqual(await post(build(self.gate())), (503, "source_unavailable", 1))
            self.assertEqual(self.path.read_bytes(), raw)

    async def test_slow_save_is_bounded_and_slots_recovered(self) -> None:
        gate = Gate(Limits(deadline_s=0.12), path=self.path)
        app = build(gate)
        release = threading.Event()
        save = gate._save

        def delayed() -> bool:
            release.wait(1.5)
            return save()

        with patch.object(gate, "_save", side_effect=delayed):
            start = time.monotonic()
            try:
                calls = [asyncio.create_task(post(app)) for _ in range(2)]
                await asyncio.sleep(0.03)
                self.assertEqual(await post(app), (503, "busy", 1))
                self.assertEqual(await asyncio.gather(*calls), [(503, "deadline_exceeded", 1)] * 2)
                self.assertLess(time.monotonic() - start, 0.6)
                self.assertEqual(gate._inflight, 2)
            finally:
                release.set()
            for _ in range(100):
                if gate._inflight == 0:
                    break
                await asyncio.sleep(0.01)
        self.assertEqual((gate._total, gate._inflight), (2, 0))
        self.assertEqual((await post(app))[:2], (200, "no_page"))

    async def test_write_error_rolls_back_and_recovers_next_day(self) -> None:
        gate = self.gate()
        with patch("os.replace", side_effect=OSError):
            self.assertEqual(await post(build(gate)), (503, "source_unavailable", 1))
        self.assertEqual((gate._total, gate._visitors), (0, {}))
        self.assertEqual(gate.admit("a").error, "source_unavailable")
        self.day = "2027-01-01"
        self.assertEqual((await post(build(gate)))[:2], (200, "no_page"))
        self.assertEqual(self.gate()._total, 1)

    async def test_restart_concurrent_cutoff_and_midnight(self) -> None:
        counts = {str(i): 40 for i in range(9)}
        counts["9"] = 39
        self.write(json.dumps({"day": self.day, "total": 399, "visitors": counts}).encode())
        gate = self.gate()
        for _ in range(5):
            self.assertEqual(gate.admit("0").error, "daily_visitor_limit")
        self.assertEqual(self.gate()._total, 399)
        pair = await asyncio.gather(*(asyncio.to_thread(gate.charge, k) for k in ("a", "b")))
        self.assertCountEqual(pair, [None, "daily_total_limit"])
        restarted = self.gate()
        self.assertEqual(restarted.admit("0").error, "daily_total_limit")
        self.day = "2027-01-01"
        self.assertIsNone(restarted.charge("0"))
        self.assertEqual(self.gate()._total, 1)

    def test_flock_owner_and_file(self) -> None:
        with self.path.open("xb") as stream, (self.folder / "other").open("xb") as other:
            fd = stream.fileno()
            self.assertFalse(_holds_lock(os.getpid(), fd))
            fcntl.flock(fd, fcntl.LOCK_EX)
            self.assertTrue(_holds_lock(os.getpid(), fd))
            self.assertFalse(_holds_lock(os.getpid(), other.fileno()))
            fcntl.flock(fd, fcntl.LOCK_UN)
            self.assertFalse(_holds_lock(os.getpid(), fd))


if __name__ == "__main__":
    unittest.main()
