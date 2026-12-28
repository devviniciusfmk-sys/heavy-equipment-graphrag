"""Builds Evidence JSON from the REAL data of block A (A 381d6d0: data/*.md read by load_graph).

REAL: nodes, edges, serial ranges, section headings and bodies, the one safety node and its name.
SIMULATED: the retrieval. Block B needs PostgreSQL with pgvector, which is not available where
this was written, so each Evidence below only follows the contract shape (found_by, score,
route). The administrator can replace it with the real B output; see tests/answer/test_real_a.py.

Run (needs the A tree and `psycopg` importable; a stub is enough, loading does not connect):
    PYTHONPATH=<A>/src:<stub> python tests/fixtures/build_real.py <A>/data
Output: tests/fixtures/real/*.json (committed, so the tests need neither A nor a database).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from equip.ingest import load_graph  # type: ignore[import-not-found,unused-ignore]

OUT = Path(__file__).parent / "real"


def lower(serials: str) -> int:
    return int(re.match(r"[\[(](\d+),", serials).group(1))  # type: ignore[union-attr]


def covers(serials: str, serial: int) -> bool:
    m = re.match(r"[\[(](\d+),(\d*)[\])]", serials)
    assert m
    return int(m.group(1)) <= serial and (m.group(2) == "" or serial < int(m.group(2)))


def bounds(serials: str) -> tuple[int, int | None]:
    m = re.match(r"[\[(](\d+),(\d*)[\])]", serials)
    assert m
    return int(m.group(1)), (int(m.group(2)) if m.group(2) else None)


def main(data: Path) -> None:
    g: Any = load_graph(data)  # typed as Any so the check is the same with or without A installed
    nodes: dict[str, Any] = {n.id: n for n in g.nodes}
    secs: dict[str, Any] = {s.id: s for s in g.sections}
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.json"):
        old.unlink()
    safety = [e for e in g.edges if e.rel == "REQUIRES_SAFETY"]
    for i, se in enumerate(sorted(safety, key=lambda e: (e.src, e.model, e.section_id)), 1):
        serial = lower(se.serials)
        mine = [
            e
            for e in g.edges
            if e.model == se.model
            and covers(e.serials, serial)
            and e.src == se.src
            and secs[e.section_id].status == "current"
        ]
        other = sorted(
            {
                e.src
                for e in g.edges
                if e.model == se.model and e.src.startswith("procedure:") and e.src != se.src
            }
        )
        noise = [
            e
            for e in g.edges
            if e.model == se.model
            and covers(e.serials, serial)
            and other
            and e.src == other[0]
            and secs[e.section_id].status == "current"
        ]
        chosen = mine + noise
        specs = {
            e.dst
            for e in mine
            if e.rel == "HAS_SPEC" and nodes[e.dst].spec is not None
        }
        conflict = len({nodes[d].spec.quantity for d in specs}) < len(specs)
        steps: list[dict[str, Any]] = []
        for n, e in enumerate(chosen, 1):
            lo, hi = bounds(e.serials)
            steps.append(
                {
                    "edge_id": n,
                    "src": e.src,
                    "rel": e.rel,
                    "dst": e.dst,
                    "section_id": e.section_id,
                    "model": e.model,
                    "serial_from": lo,
                    "serial_to": hi,
                }
            )
        ids = {x for s in steps for x in (s["src"], s["dst"])}
        facts: list[dict[str, Any]] = []
        for s in steps:
            node = nodes[s["dst"]]
            if s["dst"] in {f["node_id"] for f in facts}:
                continue
            f: dict[str, Any] = {
                "node_id": node.id,
                "kind": node.kind,
                "name": node.name,
                "section_id": s["section_id"],
            }
            if node.spec is not None:
                f["value"] = node.spec.value
                f["unit"] = node.spec.unit
            facts.append(f)
        sections = [
            {
                "section_id": sid,
                "heading": secs[sid].heading,
                "score": 0.5,
                "found_by": ["keyword", "graph"],
                "body": secs[sid].body,
            }
            for sid in dict.fromkeys(s["section_id"] for s in steps)
        ]
        words = se.src.split(":", 1)[1].replace("-", " ")
        data_out = {
            "case": {
                "id": f"real-{i:02d}",
                "source": "A 381d6d0 real data; retrieval simulated (B needs PostgreSQL)",
                "model": se.model,
                "serial": serial,
                "question": f"What do I need to {words} on the {se.model}?",
                "procedure": se.src,
                "safety": se.dst,
                "edge_section": se.section_id,
                "expect": "conflicting_sources" if conflict else "answered",
                "noise_procedure": other[0] if other else None,
            },
            "evidence": {
                "route": "lookup",
                "machine": {"model": se.model, "serial": serial},
                "sections": sections,
                "paths": [{"steps": [s], "ends_at": s["dst"]} for s in steps],
                "facts": facts,
                "truncated": False,
                "verified_repairs": {},
            },
        }
        assert ids
        (OUT / f"real-{i:02d}.json").write_text(
            json.dumps(data_out, indent=2, ensure_ascii=False) + "\n"
        )
    print(len(safety), "cases")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
