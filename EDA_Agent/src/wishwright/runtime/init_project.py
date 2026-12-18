"""工程初始化：按总规划 §9 新结构建板目录（真相/过程/证据/发布/工程五区）。

新建默认 Output/<slug>/，可指定 root；同名走显式打开或另取目录，不覆盖。
"""
from pathlib import Path

from ..artifacts import store
from ..paths import board_dir, task_dir, OUTPUT_ROOT
from ..checks import contract
from .. import layout
from . import state as st

SUBDIRS = [
    layout.REQ, layout.DEC, layout.SCHEME, layout.DESIGN,
    layout.RESEARCH, layout.REFS,
    layout.EDA, layout.RELEASES, layout.FIRMWARE, layout.REPORT, layout.REVISION,
]
TASK_SUBDIRS = [layout.STAGES, layout.BUILD, layout.REVIEW, layout.JOURNAL]
# 全自动模式信封必备字段（00-codex §7.2）：板级成本与模型调用成本分账
ENVELOPE_REQUIRED = ["board_cost_cap_cny", "model_cost_cap_cny", "max_layers",
                     "destructive_allowed", "non_goals", "external_fetch"]


def init_board(slug: str, mode: str = "new", task_id: str | None = None,
               root: Path | None = None, interaction: str = "interactive",
               envelope: dict | None = None, name: str | None = None,
               open_existing: bool = False) -> Path:
    board = board_dir(slug, root)
    task_id = task_id or f"{slug}-t1"
    if board.exists():
        if not open_existing:
            raise FileExistsError(f"板目录已存在: {board}（显式 open_existing=True 打开，或另取 slug）")
        return board
    if interaction == "auto":
        missing = [k for k in ENVELOPE_REQUIRED if k not in (envelope or {})]
        if missing:
            raise ValueError(f"全自动模式授权信封字段不全: {missing}（补齐信封，或转交互模式）")
    for sub in SUBDIRS:
        (board / sub).mkdir(parents=True, exist_ok=True)
    for sub in (layout.EDA, layout.RELEASES, layout.RESEARCH):
        (board / sub / ".gitkeep").touch()
    board_obj = {
        "board_id": slug, "name": name or slug, "mode": mode,
        "baseline_version": 0, "active_task": task_id,
        "eda_path": layout.EDA + "/", "interaction": interaction,
        "envelope": envelope or {},
    }
    errs = contract.validate(board_obj, contract.load_schema("board"))
    if errs:
        raise ValueError(f"board.json 契约不过: {errs}")
    store.write_json(layout.board_file(board), board_obj)
    init_task(board, task_id, mode, goal=f"{name or slug} 首版设计",
              input_baseline_version=0,
              budget={"model_cost_cap_cny": (envelope or {}).get("model_cost_cap_cny", 2.0)})
    return board


def init_task(board: Path, task_id: str, mode: str, goal: str,
              input_baseline_version: int, budget: dict, changes_ref=None) -> Path:
    td = task_dir(board, task_id)
    for sub in TASK_SUBDIRS:
        (td / sub).mkdir(parents=True, exist_ok=True)
        (td / sub / ".gitkeep").touch()
    board_obj = store.read_json(layout.board_file(board))
    task_obj = {"task_id": task_id, "board_id": board_obj["board_id"], "mode": mode,
                "goal": goal, "input_baseline_version": input_baseline_version,
                "budget": budget, "changes_ref": changes_ref}
    errs = contract.validate(task_obj, contract.load_schema("task"))
    if errs:
        raise ValueError(f"task.json 契约不过: {errs}")
    store.write_json(td / layout.TASK_FILE, task_obj)
    state = st.init_state(task_id)
    errs = contract.validate(state, contract.load_schema("state"))
    if errs:
        raise ValueError(f"state.json 契约不过: {errs}")
    st.save_state(board, task_id, state)
    board_obj["active_task"] = task_id
    store.write_json(layout.board_file(board), board_obj)
    return td


def open_board(slug: str, root: Path | None = None) -> Path:
    board = board_dir(slug, root)
    if not (layout.board_file(board)).exists():
        raise FileNotFoundError(f"非有效板目录（缺 board.json）: {board}")
    return board