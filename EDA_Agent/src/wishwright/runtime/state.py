"""状态机：state.json 唯一状态真源；检查点、心跳、待重算标记。"""
from datetime import datetime, timezone
from pathlib import Path

from ..artifacts import store
from ..paths import task_dir
from .. import layout


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_state(task_id: str, stage: str = "P0") -> dict:
    return {"task_id": task_id, "stage": stage, "status": "pending",
            "work_packages": [], "checkpoints": [], "blocked_reason": None,
            "stale": [], "heartbeat": _now(), "next_action": "dispatch P0"}


def load_state(board: Path, task_id: str) -> dict:
    return store.read_json(layout.state_file(board, task_id))


def save_state(board: Path, task_id: str, state: dict) -> Path:
    state["heartbeat"] = _now()
    return store.write_json(layout.state_file(board, task_id), state)


def transition(state: dict, stage: str, status: str, next_action=None, blocked_reason=None) -> dict:
    state["stage"] = stage
    state["status"] = status
    state["next_action"] = next_action
    state["blocked_reason"] = blocked_reason
    state["heartbeat"] = _now()
    return state


def add_checkpoint(state: dict, label: str, data: dict) -> dict:
    state["checkpoints"].append({"label": label, "at": _now(), "data": data})
    return state


def mark_stale(state: dict, ids: list[str]) -> dict:
    for i in ids:
        if i not in state["stale"]:
            state["stale"].append(i)
    return state


def resume(board: Path, task_id: str) -> dict:
    """关会话重开：从 state.json 读待办继续，不依赖会话记忆。"""
    state = load_state(board, task_id)
    pending = [w for w in state.get("work_packages", [])
               if w.get("status") in ("pending", "running", "stale")]
    return {"task_id": task_id, "stage": state["stage"], "status": state["status"],
            "next_action": state.get("next_action"), "blocked_reason": state.get("blocked_reason"),
            "last_checkpoint": state["checkpoints"][-1] if state["checkpoints"] else None,
            "pending_wps": pending, "stale": state.get("stale", [])}