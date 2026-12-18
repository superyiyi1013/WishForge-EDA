"""看门狗三态的脚本可查子集（00-codex §10.2）。

停摆：心跳超时。空转：同输入重复失败仍付费。偏航：工作包需求关联断裂。
周期目标对齐审计（廉价模型调用）属三期，此处只做确定性信号，不冒充模型审计。
"""
from datetime import datetime, timezone
from pathlib import Path

from ..artifacts import store
from ..checks import gates
from .. import layout
from . import budget


def _age_seconds(iso: str) -> float:
    try:
        t = datetime.fromisoformat(iso)
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - t).total_seconds()
    except (ValueError, TypeError):
        return float("inf")


def assess(board: Path, task_id: str, timeout_s: int = 900) -> dict:
    state = store.read_json(layout.state_file(board, task_id))
    stalled = _age_seconds(state.get("heartbeat", "")) > timeout_s

    spinning = False
    ledger = layout.task_dir(board, task_id) / layout.JOURNAL / "budget.jsonl"
    if ledger.exists():
        import json
        seen: dict = {}
        for line in ledger.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("failure"):
                key = e.get("input_hash")
                seen[key] = seen.get(key, 0) + 1
        spinning = any(v >= 2 for v in seen.values())

    req = gates.requirement_lock(board) or {}
    valid = set(req.get("metric_ids", []))
    drift = []
    for wp in state.get("work_packages", []):
        refs = wp.get("requirement_refs")
        if wp.get("stage") in ("P2", "P3", "P4", "P5", "P6"):
            if not refs or not set(refs) <= valid:
                drift.append(wp.get("wp_id"))
    return {"stalled": stalled, "spinning": spinning, "drifting": bool(drift),
            "details": {"heartbeat_age_s": round(_age_seconds(state.get("heartbeat", "")), 1),
                        "drift_wps": drift, "timeout_s": timeout_s}}