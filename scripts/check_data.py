#!/usr/bin/env python3
"""Check the synthetic corpus. Validate graph structure, diagnostic paths, and manual prose."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from equip.ingest.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
