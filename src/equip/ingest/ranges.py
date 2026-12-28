"""Serial ranges use the same spelling as a Postgres int4range."""

from __future__ import annotations

import re

_RANGE = re.compile(r"^\[(\d+),(\d*)\)$")
_OPEN = 2_147_483_647


def bounds(serials: str) -> tuple[int, int] | None:
    match = _RANGE.fullmatch(serials)
    if match is None:
        return None
    lo = int(match.group(1))
    hi_text = match.group(2)
    hi = int(hi_text) if hi_text else _OPEN
    if lo < 1 or hi <= lo:
        return None
    return lo, hi


def overlaps(left: str, right: str) -> bool:
    left_bounds = bounds(left)
    right_bounds = bounds(right)
    if left_bounds is None or right_bounds is None:
        return False
    left_lo, left_hi = left_bounds
    right_lo, right_hi = right_bounds
    return left_lo < right_hi and right_lo < left_hi
