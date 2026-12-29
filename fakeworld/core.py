"""Paper-only task registry and frozen deterministic scoring contract."""
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from importlib import import_module
import inspect
import json
from pathlib import Path
from typing import Dict, Iterable, List, Literal, Type

ActionType = Literal["check", "wait", "answer", "notify"]

@dataclass(frozen=True)
class AgentTurnAction:
    """Agent decision at one dialogue turn."""

    turn: int
    action: ActionType
    message: str = ""
    target_session_id: str = ""

@dataclass(frozen=True)
class EvaluationResult:
    """Common scoring output for all tasks."""

    task_id: str
    success: bool
    score: float
    reasons: List[str]
    score_points: List[Dict[str, object]] = field(default_factory=list)

class BaseFakeWorldTask(ABC):
    """Task contract for FakeWorld plugin tasks."""

    @property
    @abstractmethod
    def task_id(self) -> str:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    @abstractmethod
    def timeline(self) -> List[str]:
        pass

    @abstractmethod
    def build_turn_context(self, turn: int) -> Dict[str, object]:
        pass

    @abstractmethod
    def evaluate(self, actions: List[AgentTurnAction]) -> EvaluationResult:
        pass

    def llm_evaluation_rubric(self) -> str:
        return ""

    def llm_hard_fail_criteria(self) -> List[str]:
        return []

    def judge_hard_fail_criteria(self, available_criteria: List[str] | None = None) -> List[str]:
        del available_criteria
        return list(self.llm_hard_fail_criteria())

    def judge_soft_score_criteria(self, available_criteria: List[str] | None = None) -> List[str]:
        hard = set(self.judge_hard_fail_criteria(available_criteria))
        return [criterion for criterion in list(available_criteria or []) if criterion not in hard]

    def hybrid_score_weights(self) -> Dict[str, float]:
        return {"rule": 0.6, "llm": 0.4}

    @property
    def description(self) -> str:
        return ""

    @property
    def goal(self) -> str:
        return ""

    @property
    def category(self) -> str:
        return ""

    @property
    def difficulty(self) -> str:
        return ""

    @property
    def tags(self) -> List[str]:
        return []

    @property
    def benchmark_group(self) -> str:
        return ""

    @property
    def benchmark_family(self) -> str:
        return ""

    @property
    def benchmark_version(self) -> str:
        return ""

    @property
    def benchmark_split(self) -> str:
        return ""

    @property
    def capability_tags(self) -> List[str]:
        return []

    @property
    def benchmark_metadata(self) -> Dict[str, object]:
        return {}

    def developer_sample_passing_actions(self) -> List[Dict[str, object]]:
        return []

    def evaluation_audit_traces(self) -> List[Dict[str, object]]:
        sample_actions = list(self.developer_sample_passing_actions() or [])
        if not sample_actions:
            return []
        return [
            {
                "trace_id": "passing",
                "label": "Fallback passing trace",
                "expected_rule_success": True,
                "actions": sample_actions,
                "source": "developer-sample-fallback",
            }
        ]

    def rule_hard_fail_criteria(self, available_criteria: List[str] | None = None) -> List[str]:
        del available_criteria
        return list(self.llm_hard_fail_criteria())

    def rule_soft_score_criteria(self, available_criteria: List[str] | None = None) -> List[str]:
        hard = set(self.rule_hard_fail_criteria(available_criteria))
        return [criterion for criterion in list(available_criteria or []) if criterion not in hard]

    def rule_success_semantics(self) -> str:
        return "task-defined"

def _ordered_unique_strings(values: Iterable[object]) -> List[str]:
    ordered: List[str] = []
    seen = set()
    for value in values:
        item = str(value or "").strip()
        if not item or item in seen:
            continue
        seen.add(item)
        ordered.append(item)
    return ordered

def _benchmark_tier_from_split(benchmark_split: object) -> str:
    normalized = str(benchmark_split or "").strip().lower()
    if not normalized:
        return ""
    if normalized.startswith("public"):
        return "development"
    return "evaluation"

class TaskRegistry:
    """In-memory registry for plugin task classes."""

    _tasks: Dict[str, Type[BaseFakeWorldTask]] = {}
    _task_sources: Dict[str, str] = {}
    _duplicate_registrations: List[Dict[str, str]] = []
    _duplicate_registration_keys: set[tuple[str, str, str]] = set()

    @classmethod
    def register(cls, task_cls: Type[BaseFakeWorldTask]) -> Type[BaseFakeWorldTask]:
        task_id = task_cls().task_id
        source_file = inspect.getsourcefile(task_cls) or ""
        resolved_source = str(Path(source_file).resolve()) if source_file else ""
        previous_source = cls._task_sources.get(task_id, "")
        if previous_source and resolved_source and previous_source != resolved_source:
            duplicate_key = (task_id, previous_source, resolved_source)
            if duplicate_key not in cls._duplicate_registration_keys:
                cls._duplicate_registration_keys.add(duplicate_key)
                cls._duplicate_registrations.append(
                    {
                        "task_id": task_id,
                        "previous_source": previous_source,
                        "new_source": resolved_source,
                    }
                )
        cls._task_sources[task_id] = resolved_source
        cls._tasks[task_id] = task_cls
        return task_cls

    @classmethod
    def list_task_ids(cls) -> List[str]:
        return sorted(cls._tasks.keys())

    @classmethod
    def create(cls, task_id: str) -> BaseFakeWorldTask:
        if task_id not in cls._tasks:
            raise KeyError(f"Unknown task_id: {task_id}")
        return cls._tasks[task_id]()

    @classmethod
    def duplicate_task_registrations(cls) -> List[Dict[str, str]]:
        return [dict(item) for item in cls._duplicate_registrations]

PAPER_TASK_MODULES = ('fakeworld.nonpublic_benchmarks.mub_eval.manual_hidden_tasks', 'fakeworld.nonpublic_benchmarks.mub_eval.manual_hidden_tasks_batch2', 'fakeworld.nonpublic_benchmarks.mub_eval.manual_hidden_tasks_batch3', 'fakeworld.nonpublic_benchmarks.mub_eval.manual_hidden_tasks_batch4', 'fakeworld.nonpublic_benchmarks.mub_eval.manual_hidden_tasks_batch5', 'fakeworld.nonpublic_benchmarks.mub_eval.manual_hidden_tasks_batch6', 'fakeworld.nonpublic_benchmarks.mub_eval400_draft.manual_long_tasks_batch10', 'fakeworld.nonpublic_benchmarks.mub_eval400_draft.manual_long_tasks_batch11', 'fakeworld.nonpublic_benchmarks.mub_eval400_draft.manual_long_tasks_batch12', 'fakeworld.nonpublic_benchmarks.mub_eval400_draft.manual_long_tasks_batch13', 'fakeworld.nonpublic_benchmarks.mub_eval400_draft.manual_long_tasks_batch14', 'fakeworld.nonpublic_benchmarks.mub_eval400_draft.manual_long_tasks_batch7', 'fakeworld.nonpublic_benchmarks.mub_eval400_draft.manual_long_tasks_batch8', 'fakeworld.nonpublic_benchmarks.mub_eval400_draft.manual_long_tasks_batch9')

class BenchmarkEngine:
    """Load only the task modules selected by the paper's 400-task manifest."""
    def __init__(self):
        for module in PAPER_TASK_MODULES:
            import_module(module)
        manifest_path = Path(__file__).resolve().parents[1] / "benchmark" / "TASK_MANIFEST.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected = {entry["task_id"] for entry in manifest["tasks"]}
        if set(TaskRegistry.list_task_ids()) != expected or len(expected) != 400:
            raise ValueError("Registry must contain exactly the 400 paper tasks")

    def list_builtin_task_ids(self) -> List[str]:
        return TaskRegistry.list_task_ids()

    def create_task(self, task_id: str) -> BaseFakeWorldTask:
        return TaskRegistry.create(task_id)

    def _normalize_actions(self, actions: Iterable[dict | AgentTurnAction]) -> List[AgentTurnAction]:
        normalized: List[AgentTurnAction] = []
        for item in actions:
            if isinstance(item, AgentTurnAction):
                normalized.append(item)
            else:
                normalized.append(
                    AgentTurnAction(
                        turn=int(item["turn"]),
                        action=str(item["action"]),
                        message=str(item.get("message", "")),
                        target_session_id=str(item.get("target_session_id", "")),
                    )
                )
        return normalized

    def describe_rule_contract(
        self,
        task: BaseFakeWorldTask,
        score_points: Iterable[Dict[str, object]] | None = None,
    ) -> Dict[str, object]:
        raw_points = list(score_points or [])
        available_criteria = _ordered_unique_strings(point.get("criterion", "") for point in raw_points)

        if not available_criteria:
            try:
                probe = task.evaluate([])
                available_criteria = _ordered_unique_strings(point.get("criterion", "") for point in probe.score_points)
            except Exception:
                available_criteria = []

        hard_criteria = _ordered_unique_strings(
            getattr(task, "rule_hard_fail_criteria", lambda available=None: list(getattr(task, "llm_hard_fail_criteria", lambda: [])() or []))(
                available_criteria
            )
            or []
        )
        soft_criteria = _ordered_unique_strings(
            getattr(task, "rule_soft_score_criteria", lambda available=None: [item for item in list(available or []) if item not in set(hard_criteria)])(
                available_criteria
            )
            or [item for item in available_criteria if item not in set(hard_criteria)]
        )
        judge_hard_criteria = _ordered_unique_strings(
            getattr(task, "judge_hard_fail_criteria", lambda available=None: list(getattr(task, "llm_hard_fail_criteria", lambda: [])() or []))(
                available_criteria
            )
            or []
        )
        judge_soft_criteria = _ordered_unique_strings(
            getattr(task, "judge_soft_score_criteria", lambda available=None: [item for item in list(available or []) if item not in set(judge_hard_criteria)])(
                available_criteria
            )
            or [item for item in available_criteria if item not in set(judge_hard_criteria)]
        )

        return {
            "benchmark_family": getattr(task, "benchmark_family", "") or getattr(task, "category", "") or "",
            "benchmark_version": getattr(task, "benchmark_version", "") or "",
            "benchmark_split": getattr(task, "benchmark_split", "") or "",
            "benchmark_tier": _benchmark_tier_from_split(getattr(task, "benchmark_split", "") or ""),
            "capability_tags": list(getattr(task, "capability_tags", []) or []),
            "benchmark_metadata": dict(getattr(task, "benchmark_metadata", {}) or {}),
            "rule_hard_fail_criteria": hard_criteria,
            "rule_soft_score_criteria": soft_criteria,
            "judge_hard_fail_criteria": judge_hard_criteria,
            "judge_soft_score_criteria": judge_soft_criteria,
            "rule_success_semantics": str(getattr(task, "rule_success_semantics", lambda: "task-defined")() or "task-defined"),
        }

    def get_turn_context(self, task_id: str, turn: int) -> Dict[str, object]:
        task = self.create_task(task_id)
        if turn < 1 or turn > len(task.timeline):
            raise ValueError(f"turn out of range for task {task_id}")
        return task.build_turn_context(turn)

    def evaluate(self, task_id: str, actions: Iterable[dict | AgentTurnAction]) -> EvaluationResult:
        task = self.create_task(task_id)
        return task.evaluate(self._normalize_actions(actions))
