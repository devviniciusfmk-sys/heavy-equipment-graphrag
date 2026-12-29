from __future__ import annotations

import unittest
from pathlib import Path

from equip.answer.refusal import asked_kind, asks_for_value, is_out_of_scope
from equip.integration import from_corpus
from equip.retrieval.route import route
from equip.schemas import AskRequest

CORPUS_DIR = Path(__file__).resolve().parents[2] / "data" / "corpus"


class SimpleQuestionsTests(unittest.TestCase):
    def test_fault_code_e42_is_in_scope(self) -> None:
        self.assertFalse(is_out_of_scope("What does E42 mean?"))

    def test_how_tight_is_in_scope_and_asks_torque_value(self) -> None:
        q = "How tight should the swing motor seal be?"
        self.assertFalse(is_out_of_scope(q))
        self.assertTrue(asks_for_value(q))
        self.assertEqual(asked_kind(q), "torque")
        self.assertEqual(route(q, set()), "diagnose")

    def test_lockout_questions_route_to_diagnose(self) -> None:
        self.assertEqual(
            route("Which lockout applies before replacing the swing seal?", set()),
            "diagnose",
        )
        self.assertEqual(
            route("Do I need to lock out before replacing the swing seal?", set()),
            "diagnose",
        )

    def test_e42_hybrid_returns_cause_with_citation(self) -> None:
        retriever = from_corpus(CORPUS_DIR)
        for question in ("What does E42 mean?", "What is fault code E42?"):
            ans = retriever.ask(
                AskRequest(
                    question=question,
                    machine_model="PX-210",
                    serial_number="5200",
                    mode="hybrid",
                    clearance=["public", "dealer"],
                )
            )
            self.assertFalse(ans.refused)
            self.assertTrue(ans.citations)
            self.assertTrue(ans.text.strip())
            self.assertIn("worn swing seal", ans.text.lower())

    def test_how_tight_swing_seal_by_serial_with_safety_and_no_cross_serial(self) -> None:
        retriever = from_corpus(CORPUS_DIR)
        ans_4999 = retriever.ask(
            AskRequest(
                question="How tight should the swing motor seal be?",
                machine_model="PX-210",
                serial_number="4999",
                mode="hybrid",
                clearance=["public", "dealer"],
            )
        )
        ans_5000 = retriever.ask(
            AskRequest(
                question="How tight should the swing motor seal be?",
                machine_model="PX-210",
                serial_number="5000",
                mode="hybrid",
                clearance=["public", "dealer"],
            )
        )
        ans_5200 = retriever.ask(
            AskRequest(
                question="How tight should the swing motor seal be?",
                machine_model="PX-210",
                serial_number="5200",
                mode="hybrid",
                clearance=["public", "dealer"],
            )
        )
        ans_para = retriever.ask(
            AskRequest(
                question="What is the swing motor seal torque?",
                machine_model="PX-210",
                serial_number="5200",
                mode="hybrid",
                clearance=["public", "dealer"],
            )
        )
        for ans in (ans_4999, ans_5000, ans_5200, ans_para):
            self.assertFalse(ans.refused)
            self.assertTrue(ans.citations)
            self.assertTrue(ans.safety)
        self.assertIn("210 N·m", ans_4999.text)
        self.assertNotIn("245 N·m", ans_4999.text)
        self.assertIn("245 N·m", ans_5000.text)
        self.assertNotIn("210 N·m", ans_5000.text)
        self.assertIn("245 N·m", ans_5200.text)
        self.assertNotIn("210 N·m", ans_5200.text)
        self.assertIn("245 N·m", ans_para.text)
        self.assertNotIn("210 N·m", ans_para.text)

    def test_unrelated_question_remains_out_of_scope(self) -> None:
        self.assertTrue(is_out_of_scope("What is the capital of France?"))


if __name__ == "__main__":
    unittest.main()
