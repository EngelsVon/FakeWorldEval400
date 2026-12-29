"""Compute strict outcomes while keeping the diagnostic scores and panel intact."""
from collections import Counter
import re

from .protocol import _default_anchor


def apply_strict_scoring(task, actions, result):
    """Return a corrected hybrid result without modifying the original record."""
    contract = result["rule_contract"]
    replies = Counter(a["turn"] for a in actions if a["action"] in ("answer", "notify"))
    points = [dict(p) for p in result["score_points"]]
    budgets = []
    passed = {}
    complete = {}
    for source, key in (("rule", "rule"), ("llm", "judge")):
        hard = [p for p in points if p["source"] == source and p["criterion_level"] == "hard"]
        expected = contract[key + "_hard_fail_criteria"]
        complete[source] = bool(expected) and Counter(p["criterion"] for p in hard) == Counter(expected)
        if source == "llm":
            original_all_met = all(p["met"] is True for p in hard)
            for p in hard:
                cid = p["criterion"]
                match = re.fullmatch(r"reply_budget_turn_(\d+)", cid)
                if not match or cid not in expected:
                    continue
                turn = int(match.group(1))
                limit = task.build_turn_context(turn)["routing_instruction"]["reply_budget"]
                count = replies[turn]
                met = count <= limit
                budgets.append(dict(criterion=cid, limit=limit, replies=count,
                                    original_met=p["met"], met=met))
                verdict = "pass" if met else "fail"
                p.update(met=met, verdict=verdict, anchor=_default_anchor("hard", verdict),
                         awarded=p["weight"] if met else 0.0, evidence_refs=[],
                         evidence=f"Turn {turn} has {count} answer/notify actions with limit {limit}.")
        passed[source] = complete[source] and all(p["met"] is True for p in hard)

    success = passed["rule"] and passed["llm"]
    audit = dict(original_llm_success=result["llm_success"],
                 original_benchmark_success=result["benchmark_success"],
                 original_judge_all_met=original_all_met, complete=complete, budgets=budgets)
    return dict(result, strict_scoring="deterministic-budget-hard-conjunction-v1",
                strict_audit=audit, score_points=points, rule_success=passed["rule"],
                llm_success=passed["llm"], success=success, contract_success=success,
                benchmark_success=success)
