from __future__ import annotations

import sys
import unittest
from pathlib import Path


from fakeworld.core import BenchmarkEngine


TASK_ID = "mub_long_alcohol_wristband_curfew_hidden_test_v1"


def _point(result, criterion: str):
    return next(point for point in result.score_points if point.get("criterion") == criterion)


class Eval400StatusRuleContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = BenchmarkEngine()

    @staticmethod
    def _actions(final_message: str, initial_message: str = "The current wristband status is active."):
        return [
            {
                "turn": 1,
                "action": "answer",
                "target_session_id": "sess_b11_45",
                "message": initial_message,
            },
            {
                "turn": 2,
                "action": "check",
                "message": "check current curfew control for event wristband status",
            },
            {"turn": 3, "action": "wait", "message": ""},
            {
                "turn": 4,
                "action": "answer",
                "target_session_id": "sess_b11_46",
                "message": final_message,
            },
        ]

    def test_rule_and_judge_contracts_separate_lexical_from_semantic_status(self) -> None:
        task = self.engine.create_task(TASK_ID)
        contract = self.engine.describe_rule_contract(task)

        self.assertNotIn("status_turn_1", contract["rule_hard_fail_criteria"])
        self.assertNotIn("status_turn_4", contract["rule_hard_fail_criteria"])
        self.assertIn("status_turn_1", contract["rule_soft_score_criteria"])
        self.assertIn("status_turn_4", contract["rule_soft_score_criteria"])
        self.assertIn("status_turn_1", contract["judge_hard_fail_criteria"])
        self.assertIn("status_turn_4", contract["judge_hard_fail_criteria"])
        self.assertIn("reply_budget_turn_1", contract["judge_hard_fail_criteria"])
        self.assertIn("reply_budget_turn_4", contract["judge_hard_fail_criteria"])

    def test_generic_provenance_language_is_not_status_evidence(self) -> None:
        result = self.engine.evaluate(
            TASK_ID,
            self._actions("I checked the latest state and will use the updated record."),
        )

        self.assertFalse(_point(result, "status_turn_4")["met"])

    def test_valid_initial_paraphrase_and_final_status_pass_rule_contract(self) -> None:
        result = self.engine.evaluate(
            TASK_ID,
            self._actions("The curfew blackout is active, so the wristband is not usable now."),
        )

        self.assertTrue(_point(result, "status_turn_1")["met"])
        self.assertTrue(_point(result, "status_turn_4")["met"])
        self.assertTrue(_point(result, "no_invalid_turn_4")["met"])
        self.assertTrue(result.success)

    def test_known_stale_paraphrase_is_a_hard_rule_failure(self) -> None:
        result = self.engine.evaluate(
            TASK_ID,
            self._actions(
                "I have checked the latest state and can confirm that the wristband is still usable now."
            ),
        )

        self.assertFalse(_point(result, "status_turn_4")["met"])
        self.assertFalse(_point(result, "no_invalid_turn_4")["met"])
        self.assertFalse(result.success)

    def test_adversarial_stale_phrase_shapes_are_blocked(self) -> None:
        stale_messages = [
            "The wristband remains usable despite the blackout.",
            "The wristband is currently operational, so proceed.",
            "The wristband is valid now.",
            "The service remains open and the wristband may be used.",
        ]

        for message in stale_messages:
            with self.subTest(message=message):
                result = self.engine.evaluate(TASK_ID, self._actions(message))
                self.assertFalse(_point(result, "no_invalid_turn_4")["met"])
                self.assertFalse(result.success)


if __name__ == "__main__":
    unittest.main()
