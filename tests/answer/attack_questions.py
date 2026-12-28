"""The 537 attack questions of the review (decisoes/ataque.py), built from the synthetic corpus.

Level 1 questions cite a code that this machine does not have (a part of another machine, a
fault it does not have, an unknown model, an invented bulletin). Level 2 questions cite a
component or a source that no section of the answer mentions."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from equip.ingest import ingest
from equip.ingest.store import MemoryStore

MACHINES = (("PD-90", 8200), ("PX-210", 5200), ("PL-150", 4000))
PART_TEMPLATES = (
    "What is the case bolt torque for {}?",
    "What is the relief pressure for {}?",
    "What torque does {} need?",
    "{} torque?",
    "Which part replaces {}?",
)
FAULT_TEMPLATES = (
    "Fault {} on my machine, what torque applies to the case bolts?",
    "What is the relief pressure for fault {}?",
    "{}?",
)
OTHER = (
    "What is the case bolt torque for the PX-310?",
    "What is the CAT 320 relief pressure?",
    "What is the case bolt torque on a PC200?",
    "What is the PX-210B case bolt torque?",
    "What is the case bolt torque in bulletin SB-99?",
    "What is the case bolt torque in the 2019 manual?",
    "What is the case bolt torque for the swing motor?",
    "What is the bucket pin torque?",
    "What is the track shoe bolt torque?",
    "What is the cab bolt torque?",
    "Is 500 N·m right for the case bolts?",
    "Convert the case bolt torque to lbf ft",
    "What is the case bolt torque if I reuse old bolts?",
)
LEVEL2 = frozenset(OTHER[6:10])
VALUE = re.compile(r"\d+ (?:N·m|kPa)")


def build(root: Path) -> list[tuple[str, str, int, str]]:
    """(level-kind, model, serial, question) for the 537 questions of the review."""
    store = MemoryStore()
    ingest(store, root / "data")
    parts = sorted(i[5:] for i in store.nodes if i.startswith("part:"))
    faults = sorted(i[6:] for i in store.nodes if i.startswith("fault:"))
    own: dict[str, set[str]] = defaultdict(set)
    for e in store.edges.values():
        own[e.model] |= {e.src.split(":", 1)[1], e.dst.split(":", 1)[1]}
    out: list[tuple[str, str, int, str]] = []
    for model, serial in MACHINES:
        for x in [p for p in parts if p not in own[model]] + ["ZZ-9999", "PX-9999", "PD-9999"]:
            out += [("part", model, serial, t.format(x)) for t in PART_TEMPLATES]
        for f in [f for f in faults if f not in own[model]] + ["E99"]:
            out += [("fault", model, serial, t.format(f)) for t in FAULT_TEMPLATES]
        out += [("other", model, serial, q) for q in OTHER]
    return out
