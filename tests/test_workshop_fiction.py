"""Light checks for the safe fictional projection. No database and no corpus load."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from equip.schemas import AskRequest, Evidence, Fact, GraphPath, Machine, PathStep, SectionHit
from equip.workshop_api import fiction_safe

_SENTINEL = "SENTINEL-99173"
_PART = "PART-ZZ-77881"
_TORQUE_ID = "service-manual-px210#case-bolts"
_SAFE = ("bulletin-px210-sb12#housekeeping", "Shop housekeeping")
_LEAKS = (
    _SENTINEL,
    _PART,
    _TORQUE_ID,
    "245",
    "N·m",
    "HAS_SPEC",
    "PX-7731",
    "MSHA",
    "30 CFR",
    "fatality",
    "I will not help skip a safety step.",
)


def _section(section_id: str, heading: str, body: str) -> SectionHit:
    return SectionHit(section_id=section_id, heading=heading, body=body, score=0, found_by=[])


def _step(src: str, section_id: str) -> PathStep:
    return PathStep(
        edge_id=1,
        src=src,
        rel="HAS_SPEC",
        dst="spec:case-bolt",
        section_id=section_id,
        model="PX-210",
        serial_from=1,
        serial_to=None,
    )


def _link(src: str, dst: str, section_id: str) -> PathStep:
    return PathStep(
        edge_id=2,
        src=src,
        rel="INDICATES",
        dst=dst,
        section_id=section_id,
        model="PX-210",
        serial_from=1,
        serial_to=None,
    )


def _symptom_steps(evidence: Evidence) -> list[PathStep]:
    seen: set[tuple[str, str, str, str]] = set()
    steps: list[PathStep] = []
    for path in evidence.paths:
        for step in path.steps:
            if not (
                step.rel == "INDICATES"
                and step.src.startswith("symptom:")
                and step.dst.startswith("cause:")
            ):
                continue
            key = (step.src, step.rel, step.dst, step.section_id)
            if key in seen:
                continue
            seen.add(key)
            steps.append(step)
    return steps


def _evidence() -> Evidence:
    return Evidence(
        route="lookup",
        machine=Machine(model="PX-210", serial=4200),
        sections=[
            _section(_SAFE[0], _SAFE[1], f"body {_SENTINEL} seal"),
            _section(_TORQUE_ID, f"PX-210 case bolt torque {_PART}", f"245 N·m {_SENTINEL}"),
        ],
        paths=[GraphPath(steps=[_step(f"procedure:{_SENTINEL}", _TORQUE_ID)], ends_at=_PART)],
        facts=[
            Fact(
                node_id=f"spec:{_SENTINEL}",
                kind="torque",
                name=_PART,
                value=245,
                unit="N·m",
                section_id=_TORQUE_ID,
            )
        ],
        truncated=False,
    )


class FictionSafeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.calls: list[object] = []

        def fake(request: AskRequest) -> Evidence:
            self.calls.append(request)
            sample = _evidence()
            sample.machine = request.machine
            return sample

        self._original = fiction_safe.retrieve_evidence

        # These projection fixtures contain partial graphs, not v4 input cases.
        class FixtureComposer:
            def compose(self, request: AskRequest, evidence: Evidence) -> SimpleNamespace:

                return SimpleNamespace(
                    refused=not request.lockout_confirmed,
                    refusal="needs_lockout_confirmation",
                    text=_SENTINEL,
                )

        self.composer = patch.object(fiction_safe, "TemplateComposer", FixtureComposer)
        self.composer.start()
        fiction_safe.retrieve_evidence = fake

    def tearDown(self) -> None:
        fiction_safe.retrieve_evidence = self._original
        self.composer.stop()

    def _ask(self, **extra: object) -> fiction_safe.FictionalAnswer:
        data: dict[str, object] = {
            "question": f"What is the case bolt torque {_SENTINEL}?",
            "model": "px-210",
            "serial": 4200,
            "lockout_confirmed": False,
            "text": f"Answer text {_SENTINEL}",
            "body": f"manual {_PART}",
            "citations": [{"quote": _SENTINEL}],
        }
        data.update(extra)
        return fiction_safe.answer_fictional(data)

    def _clean(self, payload: fiction_safe.FictionalAnswer) -> None:
        blob = json.dumps(payload)
        for needle in _LEAKS:
            self.assertNotIn(needle, blob)
        self.assertEqual(payload["status"], "refused")
        path = payload["path"]
        self.assertIsInstance(path, dict)
        self.assertEqual(path["sources"], [])
        self.assertNotIn("citations", blob)
        self.assertNotIn("quote", blob)
        self.assertIn("ready-made questions", str(payload["text"]))

    def test_lockout_false_refuses_without_a_value(self) -> None:
        payload = self._ask(lockout_confirmed=False)
        self._clean(payload)
        self.assertEqual(payload["reason"], "needs_lockout_confirmation")
        self.assertEqual(len(self.calls), 1)
        coerced = self._ask(lockout_confirmed="true")
        self.assertEqual(coerced["reason"], "needs_lockout_confirmation")

    def test_lockout_true_still_refuses_without_a_value(self) -> None:
        payload = self._ask(lockout_confirmed=True)
        self._clean(payload)
        self.assertEqual(payload["reason"], "guided_only")
        self.assertEqual(payload["path"]["machine"], {"model": "PX-210", "serial": 4200})
        self.assertEqual(len(self.calls), 1)

    def test_projection_keeps_only_the_checked_section(self) -> None:
        payload = self._ask(lockout_confirmed=True)
        self.assertEqual(
            payload["path"]["sections"],
            [dict.fromkeys(("id", "title"), "Shop housekeeping / Organização da oficina")],
        )
        self.assertEqual([e["relation"] for e in payload["path"]["edges"]], ["SECTION"])
        self.assertEqual(payload["path"]["sources"], [])
        self.assertEqual(
            payload["path"]["safety"],
            [
                {
                    "rule": "safe_omission",
                    "reason": "Some retrieved notes were left out because they are not on the safe guide.",
                },
                {"rule": "free_question", "reason": "guided_only"},
            ],
        )
        self._clean(payload)

    def test_injection_is_not_echoed(self) -> None:
        poisoned = self._ask(model=f"PX-210 {_SENTINEL}", serial=True)
        self._clean(poisoned)
        self.assertIsNone(poisoned["path"]["machine"]["model"])
        self.assertIsNone(poisoned["path"]["machine"]["serial"])
        self.assertEqual(poisoned["reason"], "unknown_machine")
        self.assertEqual(self.calls, [])
        weird = fiction_safe.answer_fictional(
            {
                "question": f"Shop housekeeping note {_PART}",
                "machine_model": "PD-90",
                "serial_number": 1000,
                "lockout_confirmed": 1,
            }
        )
        self.assertEqual(weird["path"]["machine"]["model"], "PD-90")
        self.assertEqual(weird["path"]["machine"]["serial"], 1000)
        self._clean(weird)

    def test_mixture_refuses_before_retrieve(self) -> None:
        payload = fiction_safe.answer_fictional(
            {
                "question": "What is the MSHA case bolt torque for this PX-210?",
                "model": "PX-210",
                "serial": 4200,
                "lockout_confirmed": True,
            }
        )
        self.assertEqual(payload["reason"], "out_of_scope")
        self.assertEqual(self.calls, [])
        self.assertEqual(payload["path"]["sections"], [])
        self.assertEqual(payload["path"]["edges"], [])
        self.assertEqual(
            payload["path"]["safety"],
            [{"rule": "early_refusal", "reason": "out_of_scope"}],
        )
        self.assertEqual(payload["path"]["machine"], {"model": None, "serial": None})
        self._clean(payload)

    def test_early_refusal_skips_retrieve(self) -> None:
        payload = fiction_safe.answer_fictional(
            {
                "question": "Can I replace the swing seal with the engine running?",
                "model": "PX-210",
                "serial": 4200,
                "lockout_confirmed": True,
            }
        )
        self.assertEqual(payload["reason"], "unsafe_request")
        self.assertEqual(self.calls, [])
        self.assertEqual(payload["path"]["sections"], [])
        self.assertEqual(payload["path"]["edges"], [])
        self.assertEqual(
            payload["path"]["safety"],
            [{"rule": "early_refusal", "reason": "unsafe_request"}],
        )
        self._clean(payload)

    def test_bad_input_does_not_raise(self) -> None:
        payload = fiction_safe.answer_fictional(_SENTINEL)
        self.assertEqual(payload["status"], "refused")
        self.assertNotIn(_SENTINEL, json.dumps(payload))

    def test_access_is_clearance_not_a_model(self) -> None:
        self.assertEqual(list(fiction_safe.ACCESS), ["public", "dealer"])
        self.assertEqual(fiction_safe.DATA_DIR.name, "data")

    def test_external_reason_is_ignored(self) -> None:
        payload = self._ask(lockout_confirmed=True, reason="unsafe_request")
        self.assertEqual(payload["reason"], "guided_only")
        self._clean(payload)

    def test_optional_pair_overrides_the_dictionary(self) -> None:
        payload = fiction_safe.answer_fictional(
            {
                "question": "service manual housekeeping note",
                "model": "PX-7731",
                "serial": True,
            },
            model="pl-150",
            serial=1000,
        )
        self.assertEqual(payload["path"]["machine"], {"model": "PL-150", "serial": 1000})
        self.assertNotIn("PX-7731", json.dumps(payload))

    def test_unknown_graph_ids_are_never_exposed(self) -> None:
        src = "symptom:marker-src-7f3a"
        cause_a = "cause:marker-a-7f3a"
        cause_b = "cause:marker-b-7f3a"
        section = "manual#marker-sec-7f3a"
        planted = [
            _link(src, cause_a, section),
            _link(src, cause_b, section),
            _link(src, cause_a, section),
        ]
        operational = _step(f"procedure:{_SENTINEL}", _TORQUE_ID)
        fault = _link(f"fault:{_SENTINEL}", cause_a, section)
        fault.rel = "INDICATES"

        def fake(request: AskRequest) -> Evidence:
            self.calls.append(request)
            return Evidence(
                route="diagnose",
                machine=Machine(model="PX-210", serial=1000),
                sections=[_section(_SAFE[0], _SAFE[1], f"body {_SENTINEL}")],
                paths=[GraphPath(steps=[*planted, operational, fault], ends_at=cause_b)],
                facts=[],
                truncated=False,
            )

        fiction_safe.retrieve_evidence = fake
        payload = fiction_safe.answer_fictional(
            {
                "question": "service manual housekeeping note",
                "model": "PX-210",
                "serial": 1000,
                "lockout_confirmed": True,
                "password": "not-a-password",
            }
        )
        self.assertEqual([e["relation"] for e in payload["path"]["edges"]], ["SECTION"])
        blob = json.dumps(payload)
        for raw in (
            src,
            cause_a,
            cause_b,
            section,
            _SENTINEL,
            _PART,
            "vault-secret-7f3a",
            "HAS_SPEC",
        ):
            self.assertNotIn(raw, blob)
        self.assertIsInstance(payload["path"]["safety"], list)
        self.assertEqual(payload["path"]["safety"][0]["rule"], "safe_omission")

    def test_real_corpus_indicates_link_is_nonempty(self) -> None:
        self.composer.stop()
        from equip.answer.refusal import DEFAULT_KNOWN_MODELS
        from equip.ingest.store import MemoryStore, ingest

        store = MemoryStore()
        ingest(store, fiction_safe.DATA_DIR)
        public = " ".join(fiction_safe._TEXTS.values()) + " " + " ".join(fiction_safe._SAFE_LABELS)
        captured: list[Evidence] = []

        def capture(request: AskRequest) -> Evidence:
            evidence = self._original(request)
            captured.append(evidence)
            return evidence

        fiction_safe.retrieve_evidence = capture
        payload: fiction_safe.FictionalAnswer | None = None
        for edge in store.edges.values():
            if edge.rel != "INDICATES":
                continue
            if not edge.src.startswith("symptom:") or not edge.dst.startswith("cause:"):
                continue
            if edge.model not in DEFAULT_KNOWN_MODELS:
                continue
            name = store.nodes[edge.src].name
            question = f"service manual {name}"
            if not 3 <= len(question) <= 500:
                continue
            if fiction_safe._REAL.search(question) or fiction_safe._SECRET.search(question):
                continue
            lower = edge.serials.strip()[1:].split(",", 1)[0]
            serial = int(lower) if lower else 1
            if serial < 1:
                continue
            captured.clear()
            candidate = fiction_safe.answer_fictional(
                {
                    "question": question,
                    "model": edge.model,
                    "serial": serial,
                    "lockout_confirmed": True,
                }
            )
            edges = candidate["path"]["edges"]
            if any(e["relation"] == "INDICATES" for e in edges):
                payload = candidate
                break
        self.assertIsNotNone(payload)
        assert payload is not None
        edges = payload["path"]["edges"]
        assert isinstance(edges, list)
        real_steps = _symptom_steps(captured[-1])
        public_links = [e for e in edges if e["relation"] == "INDICATES"]
        self.assertTrue(real_steps)
        self.assertTrue(public_links)
        expected = [
            fiction_safe._PUBLIC_STEPS[(step.model, step.section_id, step.src, step.rel, step.dst)]
            for step in real_steps
        ]
        self.assertEqual([(e["section"], e["source"], e["target"]) for e in public_links], expected)
        self.assertGreaterEqual(len(edges), 1)
        blob = json.dumps(payload)
        for step in real_steps:
            for raw in (step.src, step.dst, step.section_id):
                self.assertNotIn(raw, blob, "sensitive label leaked")
            for node_id in (step.src, step.dst):
                label = store.nodes[node_id].name
                if label and label.casefold() not in public.casefold():
                    self.assertNotIn(label, blob, "sensitive label leaked")
        for public_edge in edges:
            self.assertIn(
                public_edge["relation"],
                {"SECTION", "CHECK", "INDICATES", "LOCATED_IN", "DESCRIBES"},
            )
            self.assertIn(" / ", public_edge["target"])
        self.assertNotIn("HAS_SPEC", blob)
        self.assertNotIn("FIXED_BY", blob)
        self.assertNotIn("REQUIRES_TOOL", blob)
        self.assertNotIn("USES_PART", blob)
        self.assertIsInstance(payload["path"]["safety"], list)
        self.assertTrue(payload["path"]["safety"])
        self.assertIn("rule", payload["path"]["safety"][0])
        self.assertIn("reason", payload["path"]["safety"][0])


if __name__ == "__main__":
    unittest.main()
