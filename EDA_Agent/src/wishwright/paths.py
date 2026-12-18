"""路径定位：能力源根、板目录、schemas。所有板内路径相对板目录保存。"""
from pathlib import Path

# 本文件位于 EDA_Agent/src/wishwright/paths.py
AGENT_ROOT = Path(__file__).resolve().parents[2]      # EDA_Agent/
REPO_ROOT = AGENT_ROOT.parent                          # WishForge-EDA/
SCHEMA_DIR = AGENT_ROOT / "schemas"
WORKFLOW_DIR = AGENT_ROOT / "01_workflows"
OUTPUT_ROOT = REPO_ROOT / "Output"


def board_dir(slug: str, root: Path | None = None) -> Path:
    base = Path(root) if root else OUTPUT_ROOT
    return base / slug


def task_dir(board: Path, task_id: str) -> Path:
    from . import layout
    return layout.task_dir(board, task_id)


def rel_to_board(path: Path, board: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(board.resolve())).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")