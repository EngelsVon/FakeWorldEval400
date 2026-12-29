"""Frozen-record hashing and semantic payload extraction."""
from __future__ import annotations
import hashlib
import json
from typing import Any

def canonical_hash(payload: Any) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

def _without_source(point: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in point.items() if key != "source"}

def extract_llm_evaluation(result: dict[str, Any]) -> dict[str, Any]:
    """Recover the frozen semantic-judge payload from a frozen hybrid result."""
    reasons = [
        str(reason)[5:]
        for reason in list(result.get("reasons", []) or [])
        if str(reason).startswith("LLM: ")
    ]
    if not reasons:
        panel = list(result.get("judge_panel", []) or [])
        if panel:
            reasons = list(dict(panel[-1] or {}).get("reasons", []) or [])

    return {
        "score": float(result.get("llm_score", 0.0) or 0.0),
        "success": bool(result.get("llm_success", False)),
        "contract_success": bool(result.get("llm_success", False)),
        "reasons": reasons,
        "score_points": [
            _without_source(dict(point))
            for point in list(result.get("score_points", []) or [])
            if str(point.get("source", "")) == "llm"
        ],
        "confidence": float(result.get("judge_confidence", 0.0) or 0.0),
        "uncertainty_flags": list(result.get("judge_uncertainty_flags", []) or []),
        "judge_prompt_version": str(result.get("judge_prompt_version", "") or ""),
        "judge_mode": str(result.get("judge_mode", "dual") or "dual"),
        "judge_panel_size": int(result.get("judge_panel_size", 0) or 0),
        "judge_panel_disagreement": bool(result.get("judge_panel_disagreement", False)),
        "judge_panel_details": dict(result.get("judge_panel_details", {}) or {}),
        "judge_panel": list(result.get("judge_panel", []) or []),
        "judge_token_usage": dict(result.get("judge_token_usage", {}) or {}),
        "arbiter_token_usage": dict(result.get("arbiter_token_usage", {}) or {}),
    }

def llm_decision_payload(result: dict[str, Any]) -> dict[str, Any]:
    """Fields that must remain bit-for-bit invariant during offline rescoring."""
    return {
        "judge_model": str(result.get("judge_model", "") or ""),
        "llm_score": result.get("llm_score"),
        "llm_success": result.get("llm_success"),
        "score_points": [
            point
            for point in list(result.get("score_points", []) or [])
            if str(point.get("source", "")) == "llm"
        ],
        "judge_confidence": result.get("judge_confidence"),
        "judge_uncertainty_flags": result.get("judge_uncertainty_flags"),
        "judge_prompt_version": result.get("judge_prompt_version"),
        "judge_mode": result.get("judge_mode"),
        "judge_panel_size": result.get("judge_panel_size"),
        "judge_panel_disagreement": result.get("judge_panel_disagreement"),
        "judge_panel_details": result.get("judge_panel_details"),
        "judge_panel": result.get("judge_panel"),
        "judge_token_usage": result.get("judge_token_usage"),
        "arbiter_token_usage": result.get("arbiter_token_usage"),
    }
