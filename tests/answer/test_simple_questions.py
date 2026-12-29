from __future__ import annotations

import unittest

from equip.answer.refusal import asked_kind, asks_for_value, is_out_of_scope
from equip.retrieval.route import route


class SimpleQuestionsTests(unittest.TestCase):
    def test_fault_code_e42_is_in_scope(self) -> None:
        self.assertFalse(is_out_of_scope("What does E42 mean?"))

    def test_how_tight_is_in_scope_and_asks_torque_value(self) -> None:
        q = "How tight should the swing motor seal be?"
        self.assertFalse(is_out_of_scope(q))
        self.assertTrue(asks_for_value(q))
        self.assertEqual(asked_kind(q), "torque")
        self.assertEqual(route(q, set()), "diagnose")

    def test_unrelated_question_remains_out_of_scope(self) -> None:
        self.assertTrue(is_out_of_scope("What is the capital of France?"))


if __name__ == "__main__":
    unittest.main()
