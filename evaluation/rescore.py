"""Offline strict rescoring of the original current-turn-only actor traces."""
from collections import Counter
import hashlib
import json

from runtime.engine import FlatExportBenchmark, ROOT
from .reproduce import EXPECTED_PASSES, read_json, require
from .strict import apply_strict_scoring


def rescore():
    benchmark = FlatExportBenchmark()
    rows = []
    summary = {"actor_protocol": "frozen-current-turn-only", "models": {}}
    for model in sorted(EXPECTED_PASSES):
        folder = ROOT / "paired_records" / model
        entries = read_json(folder / "PAIR_MANIFEST.json")
        require(len(entries) == 400 and {e["task_id"] for e in entries} == set(benchmark.entries),
                f"Invalid task coverage for {model}")
        counts = Counter()
        for entry in sorted(entries, key=lambda e: e["task_id"]):
            tid = entry["task_id"]
            path = folder / (tid + ".json")
            raw = path.read_bytes()
            require(hashlib.sha256(raw).hexdigest() == entry["paired_record_sha256"],
                    f"Record hash mismatch for {path}")
            pair = json.loads(raw)
            original = pair["evaluation"]["result"]
            require(tid == pair["task_id"] == original["task_id"], f"Task mismatch for {path}")
            task = benchmark.load_task(tid)
            result = apply_strict_scoring(task, pair["actor"]["actions"], original)
            audit = result["strict_audit"]
            require(all(audit["complete"].values()), f"Incomplete hard criteria for {path}")
            rule = {p["criterion"]: p["met"] for p in result["score_points"] if p["source"] == "rule"}
            for b in audit["budgets"]:
                require(rule[b["criterion"]] == b["met"], f"Budget and rule disagree for {path}")
                counts["budget_false_fail_points"] += b["met"] and not b["original_met"]
                counts["budget_false_pass_points"] += not b["met"] and b["original_met"]
            counts["records"] += 1
            counts["inconsistent_judge_labels"] += audit["original_llm_success"] != audit["original_judge_all_met"]
            counts["original_hybrid_passes"] += audit["original_benchmark_success"]
            counts["rule_passes"] += result["rule_success"]
            counts["judge_passes"] += result["llm_success"]
            counts["hybrid_passes"] += result["benchmark_success"]
            rows.append(dict(model=model, task_id=tid, turns=len(task.timeline),
                             rule_success=result["rule_success"], llm_success=result["llm_success"],
                             benchmark_success=result["benchmark_success"], **audit))
        summary["models"][model] = dict(counts, hybrid_pass_rate=counts["hybrid_passes"] / counts["records"])
    return summary, rows


if __name__ == "__main__":
    summary, rows = rescore()
    output = ROOT / "verification" / "corrected"
    output.mkdir(parents=True, exist_ok=True)
    with (output / "records.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row) + "\n")
    text = json.dumps(summary, indent=2)
    with (output / "summary.json").open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(text + "\n")
    print(text)
