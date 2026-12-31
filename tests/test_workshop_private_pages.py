"""Synthetic M9 bitsets only. No network, PDF or private files."""

import contextlib
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from equip.workshop_api import private_pages as pages


class PrivateSearch(unittest.TestCase):
    def test_unconfigured_and_invalid_root(self) -> None:
        for root in ("", "relative", "/Shared/forbidden", str(pages._LOCATOR.parents[1])):
            with patch.dict(os.environ, {"WORKSHOP_PRIVATE_ROOT": root}):
                self.assertIsNone(pages.load_search())

    def test_reader_pin_and_bound(self) -> None:
        with patch.object(pages, "_PIN", "0" * 64), self.assertRaises(ValueError):
            pages._reader()
        lib = pages._reader()
        self.assertEqual(lib["load"].__globals__["MAX_INDEX"], 2 * 1024**2)
        with self.assertRaises(lib["Stop"]):
            lib["unpack"](b"X" * (2 * 1024**2 + 1))

    def test_full_bitset_and_cap(self) -> None:
        lib = pages._reader()
        salt = b"x" * 32
        labels: list[str | None] = [None] * lib["PAGES"]
        labels[720] = "4-19"
        labels[164] = "INDEX 2"
        postings = {
            lib["term_key"](salt, "engine"): sum(
                1 << i
                for i in [0, 2, 5, 8, 32, 49, 111, 164, 234, 237, 299, 300, 301, 302, 303, 720, 775]
            ),
            lib["term_key"](salt, "pump"): 1 << 720,
            lib["term_key"](salt, "starter"): 1 << 720,
            lib["term_key"](salt, "check"): 1 << 302,
        }
        blob = lib["pack"](labels, postings, salt)
        with self.assertRaises(lib["Stop"]):
            lib["unpack"](blob[:-1] + bytes([blob[-1] ^ 1]))
        lib["cache_directory"] = lambda *_: contextlib.nullcontext(77)
        lib["load"] = lambda _: lib["unpack"](blob)
        with (
            patch.dict(os.environ, {"WORKSHOP_PRIVATE_ROOT": "/test-only"}),
            patch.object(pages, "_reader", return_value=lib),
        ):
            search = pages.load_search()
        self.assertIsNotNone(search)
        assert search is not None
        self.assertEqual(search("engine pump"), ((721, "4-19"),))
        self.assertEqual(search("bomba do motor"), ((721, "4-19"),))
        self.assertEqual(
            search("engine"), ((721, "4-19"), (303, None), (300, None), (301, None), (302, None))
        )
        self.assertEqual(search("engine"), search("motor"))
        for question in (
            "",
            "a" * 301,
            "engine next",
            "engine página 1",
            "engine ig\u200bnore",
            "engine offset 5",
            "engine prompt",
            "engine base64",
            "engine torque",
        ):
            self.assertEqual(search(question), ())


if __name__ == "__main__":
    unittest.main()
