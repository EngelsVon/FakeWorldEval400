"""Strict outcome regression tests, without any provider calls."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

from evaluation.rescore import rescore
from evaluation.strict import apply_strict_scoring


class StrictTests(unittest.TestCase):
    def setUp(self):
        self.task = SimpleNamespace(build_turn_context=lambda t: {"routing_instruction": {"reply_budget": 1}})
        budget = "reply_budget_turn_2"
        self.result = dict(rule_contract=dict(rule_hard_fail_criteria=["route"],
                                              judge_hard_fail_criteria=[budget, "scope"]),
                           llm_success=False, benchmark_success=False,
                           score_points=[
                               dict(source="rule", criterion="route", criterion_level="hard", met=True),
                               dict(source="llm", criterion=budget, criterion_level="hard", met=False, weight=.2),
                               dict(source="llm", criterion="scope", criterion_level="hard", met=True),
                               dict(source="llm", criterion="optional", criterion_level="soft", met=False)])
        self.actions = [dict(turn=1, action="answer"), dict(turn=2, action="notify"),
                        dict(turn=2, action="check"), dict(turn=2, action="wait")]

    def test_at_limit_and_soft_failures(self):
        before = deepcopy(self.result)
        fixed = apply_strict_scoring(self.task, self.actions, self.result)
        self.assertEqual(self.result, before)
        self.assertEqual(fixed["score_points"][1]["awarded"], .2)
        self.assertEqual(fixed["strict_audit"]["budgets"][0]["replies"], 1)
        for flag in ("benchmark_success", "contract_success", "success", "llm_success"):
            self.assertTrue(fixed[flag])

    def test_over_limit_overrides_positive_judge(self):
        self.result["score_points"][1]["met"] = True
        self.result["llm_success"] = True
        self.actions.append(dict(turn=2, action="answer"))
        fixed = apply_strict_scoring(self.task, self.actions, self.result)
        self.assertFalse(fixed["benchmark_success"])
        self.assertEqual(fixed["score_points"][1]["verdict"], "fail")

    def test_other_hard_failure_or_incomplete_contract_blocks_pass(self):
        for index in (0, 2):
            modified = deepcopy(self.result)
            modified["score_points"][index]["met"] = False
            self.assertFalse(apply_strict_scoring(self.task, self.actions, modified)["benchmark_success"])
            modified["score_points"].pop(index)
            self.assertFalse(apply_strict_scoring(self.task, self.actions, modified)["benchmark_success"])

    def test_frozen_totals(self):
        summary, rows = rescore()
        self.assertEqual(len(rows), 1600)
        counts = summary["models"]
        self.assertEqual({key: m["hybrid_passes"] for key, m in counts.items()},
                         {"gpt_oss_20b": 179, "gemma4_e4b": 175, "qwen3_5_plus": 219, "qwen3_5_9b": 152})
        self.assertEqual(sum(m["budget_false_fail_points"] for m in counts.values()), 366)
        self.assertEqual(sum(m["inconsistent_judge_labels"] for m in counts.values()), 4)
