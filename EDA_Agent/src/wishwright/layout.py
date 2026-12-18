"""编号布局（F-07 进化资产）：板内目录唯一真相源。

编号=流水线先后顺序：00 板级元数据 → 01 基线(需求/决策/方案/设计) → 02 证据
→ 03 任务过程 → 04 EDA工程 → 05 交付 → 06 增量改版。子目录同规则编号。
引擎所有路径构造必须经本模块，禁止散落字面量；迁移用 scaffold/migrate_layout.py。
"""
from pathlib import Path

BOARD_FILE = "00-board.json"
README_FILE = "00-README.md"
BASELINE = "01-baseline"
REQ = BASELINE + "/01-requirement"
DEC = BASELINE + "/02-decisions"
SCHEME = BASELINE + "/03-scheme"
DESIGN = BASELINE + "/04-design"
EVIDENCE = "02-evidence"
REFS = EVIDENCE + "/01-refs"
RESEARCH = EVIDENCE + "/02-research"
TASKS = "03-tasks"
EDA = "04-eda"
DELIVERY = "05-delivery"
RELEASES = DELIVERY + "/01-releases"
FIRMWARE = DELIVERY + "/02-firmware"
REPORT = DELIVERY + "/03-report"
REVISION = "06-revision"

TASK_FILE = "00-task.json"
STATE_FILE = "00-state.json"
STAGES = "01-stages"
BUILD = "02-build"
REVIEW = "03-review"
JOURNAL = "04-journal"

STAGE_ORDER = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8"]


def stage_dirname(stage: str) -> str:
    if stage in STAGE_ORDER:
        return f"{STAGE_ORDER.index(stage) + 1:02d}-{stage}"
    return stage


def task_dir(board: Path, task_id: str) -> Path:
    return Path(board) / TASKS / task_id


def stage_dir(board: Path, task_id: str, stage: str) -> Path:
    return task_dir(board, task_id) / STAGES / stage_dirname(stage)


def state_file(board: Path, task_id: str) -> Path:
    return task_dir(board, task_id) / STATE_FILE


def board_file(board: Path) -> Path:
    return Path(board) / BOARD_FILE