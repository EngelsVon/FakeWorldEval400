"""CLI entry point for the 400 paper tasks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from .engine import FlatExportBenchmark, result_dict


def _configure_stdio() -> None:
    """Prefer UTF-8 output on Windows consoles with legacy code pages."""
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")
            except Exception:
                pass


def _dump(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _load_actions(actions_file: str, actions_json: str) -> list[dict[str, object]]:
    if actions_file and actions_json:
        raise ValueError("Use either --actions-file or --actions-json, not both.")
    if actions_json:
        payload = json.loads(actions_json)
    elif actions_file:
        payload = json.loads(Path(actions_file).expanduser().read_text(encoding="utf-8"))
    else:
        payload = []
    if not isinstance(payload, list):
        raise ValueError("Actions payload must be a JSON list.")
    return [dict(item or {}) for item in payload]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the 400 paper tasks.")
    parser.add_argument("--benchmark-dir", default="", help="Optional path to the packaged benchmark directory.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list", help="List packaged tasks.")
    subparsers.add_parser("manifest", help="Show the packaged task manifest.")

    show_parser = subparsers.add_parser("show", help="Show one packaged task export.")
    show_parser.add_argument("--task-id", required=True)

    context_parser = subparsers.add_parser("context", help="Show one turn context.")
    context_parser.add_argument("--task-id", required=True)
    context_parser.add_argument("--turn", type=int, required=True)
    context_parser.add_argument("--actions-file", default="", help="JSON list of previous actor actions.")

    evaluate_parser = subparsers.add_parser("evaluate", help="Evaluate actions against one task.")
    evaluate_parser.add_argument("--task-id", required=True)
    evaluate_parser.add_argument("--actions-file", default="", help="Path to a JSON list of actions.")
    evaluate_parser.add_argument("--actions-json", default="", help="Inline JSON list of actions.")

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    benchmark_dir = Path(args.benchmark_dir).expanduser() if args.benchmark_dir else None

    try:
        engine = FlatExportBenchmark(benchmark_dir)
        if args.command == "list":
            _dump(engine.list_tasks())
            return 0
        if args.command == "manifest":
            _dump(engine.get_manifest())
            return 0
        if args.command == "show":
            _dump(engine.get_task_export(args.task_id))
            return 0
        if args.command == "context":
            _dump(engine.get_turn_context(args.task_id, args.turn, _load_actions(args.actions_file, "")))
            return 0
        if args.command == "evaluate":
            actions = _load_actions(args.actions_file, args.actions_json)
            _dump(result_dict(engine.evaluate(args.task_id, actions)))
            return 0
        parser.error(f"Unsupported command: {args.command}")
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
