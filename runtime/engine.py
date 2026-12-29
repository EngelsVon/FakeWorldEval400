"""Public 400-task view of the canonical paper evaluator."""
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
import re
from fakeworld.core import AgentTurnAction, BenchmarkEngine, EvaluationResult
ROOT = Path(__file__).resolve().parents[1]

def task_alias(task_id):
    value = re.sub(r"^mub_(long_|manual_)?", "", task_id)
    value = re.sub(r"_(semi_hidden_val|hidden_test)_v\d+$", "", value)
    return re.sub(r"_v\d+$", "", value)

class FlatExportBenchmark:
    """Compatibility facade; scoring uses the frozen source rules."""
    benchmark_name = "FakeWorldEval400"
    def __init__(self, benchmark_dir=None):
        self.directory = benchmark_dir or ROOT / "benchmark"
        self.manifest = json.loads((self.directory / "TASK_MANIFEST.json").read_text(encoding="utf-8"))
        self.entries = {t["task_id"]: t for t in self.manifest["tasks"]}
        self.aliases = {task_alias(t): t for t in self.entries}
        if len(self.aliases) != len(self.entries): raise ValueError("Ambiguous task aliases")
        self.engine = BenchmarkEngine()
    def resolve_task_id(self, task_id):
        canonical = task_id if task_id in self.entries else self.aliases.get(task_id)
        if canonical is None: raise KeyError(f"Not in paper's 400-task manifest: {task_id}")
        return canonical
    def load_task(self, task_id):
        return self.engine.create_task(self.resolve_task_id(task_id))
    def get_manifest(self): return deepcopy(self.manifest)
    def list_tasks(self):
        return [{"task_id": t, "alias": task_alias(t), "name": e["name"], "family": e["benchmark_family"]} for t,e in sorted(self.entries.items())]
    def get_task_export(self, task_id):
        task = self.load_task(task_id)
        return {"task_id": task.task_id, "name": task.name, "timeline": task.timeline,
                "turns": [task.build_turn_context(t) for t in range(1,len(task.timeline)+1)],
                "contract": self.engine.describe_rule_contract(task), "rubric": task.llm_evaluation_rubric()}
    def get_turn_context(self, task_id, turn, actions=()):
        from evaluation.protocol import actor_context
        return actor_context(self.load_task(task_id), turn, actions)
    def evaluate(self, task_id, actions):
        return self.engine.evaluate(self.resolve_task_id(task_id), actions)

def result_dict(result): return asdict(result)
