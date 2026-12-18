"""契约六目录导出层（F-25 进化资产）：引擎板目录 → 迭代交付目录。

映射（引擎布局 → 契约编号）：
  00-board.json / 00-README.md        → 00-board.json（若有）
  01-baseline/01-requirement          → 01-requirements
  01-baseline/02-decisions + 03-scheme→ 02-system
  03-verify（验证结论，若板内存在）    → 03-verify
  01-baseline/04-design               → 04-design
  04-eda/*                            → 05-eda/*
  其余评审件（03-tasks/.../03-review）→ 06-review

硬规则：
- 05-eda 内**只允许一个** .eprj3 工程目录；引擎 04-eda 下出现多个含 .eprj3 的目录即判过程板混入，拒绝导出。
- 只复制，不移动；重复导出覆盖同名副本，不动引擎原件。
"""
from __future__ import annotations

import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
OUTPUT_ROOT = REPO_ROOT / "Output"

CONTRACT_DIRS = ["01-requirements", "02-system", "03-verify", "04-design", "05-eda", "06-review"]

MAP = {
    "01-requirements": ["01-baseline/01-requirement"],
    "02-system": ["01-baseline/02-decisions", "01-baseline/03-scheme"],
    "03-verify": ["03-verify"],
    "04-design": ["01-baseline/04-design"],
}


def _projects(eda_dir: Path) -> list[Path]:
    """.eprj3 是目录工程，也是文件；两种形态都要能被数到。"""
    if not eda_dir.exists():
        return []
    hits = [p for p in eda_dir.iterdir() if p.suffix == ".eprj3"]
    hits += [d for d in eda_dir.iterdir() if d.is_dir() and any(d.glob("*.eprj3"))]
    return sorted(hits)


def _mirror(src: Path, dst: Path):
    """镜像式复制：目标先清空再拷，防止上一轮的残留（如已删的 pcb/）冒充本轮交付。"""
    if dst.is_dir():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def export_board(board: Path, out: Path) -> dict:
    board, out = Path(board), Path(out)
    projects = _projects(board / "04-eda")
    if len(projects) > 1:
        raise RuntimeError(f"04-eda 下有 {len(projects)} 个 .eprj3 工程（过程板禁入交付）："
                           f"{[p.name for p in projects]}")
    for name in CONTRACT_DIRS:
        (out / name).mkdir(parents=True, exist_ok=True)

    for name, subs in MAP.items():
        for sub in subs:
            src = board / sub
            if not src.exists():
                continue
            dst = out / name
            for item in sorted(src.iterdir()):
                target = dst / item.name
                if item.is_dir():
                    shutil.copytree(item, target, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, target)

    eda_out = out / "05-eda"
    # 05-eda 整区镜像：先清空再拷，保证"只允许一个 .eprj3 且不留上一轮过程板"
    if eda_out.exists():
        shutil.rmtree(eda_out)
    eda_out.mkdir(parents=True, exist_ok=True)
    for item in sorted((board / "04-eda").iterdir()) if (board / "04-eda").exists() else []:
        if item.name.startswith("."):
            continue
        target = eda_out / item.name
        if item.is_dir():
            _mirror(item, target)
        else:
            shutil.copy2(item, target)

    review = out / "06-review"
    for task in sorted((board / "03-tasks").glob("*")) if (board / "03-tasks").exists() else []:
        rv = task / "03-review"
        if rv.is_dir():
            for item in sorted(rv.iterdir()):
                if item.is_file() and item.name != ".gitkeep":
                    shutil.copy2(item, review / item.name)

    return {"out": str(out), "projects": [str(p) for p in projects],
            "contract_dirs": CONTRACT_DIRS}