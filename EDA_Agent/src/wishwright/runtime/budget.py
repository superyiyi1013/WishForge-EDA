"""预算计量：每调用记录、费用上限、同输入同失败不重复付费。"""
import hashlib
import json
from pathlib import Path

from ..artifacts import store
from ..paths import task_dir
from .. import layout


def _ledger(board: Path, task_id: str) -> Path:
    return task_dir(board, task_id) / layout.JOURNAL / "budget.jsonl"


def input_hash(payload) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def record(board: Path, task_id: str, entry: dict) -> None:
    p = _ledger(board, task_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def can_retry(board: Path, task_id: str, payload, failure: str) -> bool:
    """相同输入 + 相同失败 → 不重复付费。"""
    p = _ledger(board, task_id)
    if not p.exists():
        return True
    h = input_hash(payload)
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("input_hash") == h and e.get("failure") == failure:
            return False
    return True


def has_failed_input(board: Path, task_id: str, payload) -> bool:
    """同输入已有任何失败记录 → 拒派重复付费（补证据/修输入/换方法会改变哈希）。"""
    p = _ledger(board, task_id)
    if not p.exists():
        return False
    h = input_hash(payload)
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("input_hash") == h and e.get("failure"):
            return True
    return False


def spent(board: Path, task_id: str) -> float:
    p = _ledger(board, task_id)
    if not p.exists():
        return 0.0
    total = 0.0
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            total += float(json.loads(line).get("cost_cny", 0) or 0)
        except (json.JSONDecodeError, TypeError, ValueError):
            continue
    return total