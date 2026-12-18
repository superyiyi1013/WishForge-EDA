"""活板目录编号布局迁移（F-07）：旧规范名 → layout.py 编号名。

目录重命名 + 所有 JSON 内存储的板内相对路径字符串重写（最长前缀优先）。
幂等保护：检测到新布局已存在即中止，不二次迁移。不删用户文件，空旧目录仅 rmdir。
用法：python migrate_layout.py <board_dir>
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from wishwright import layout  # noqa: E402

DIR_MAP = [
    ("baseline/requirement", layout.REQ),
    ("baseline/decisions", layout.DEC),
    ("evidence/refs", layout.REFS),
    ("evidence/research", layout.RESEARCH),
    ("tasks", layout.TASKS),
    ("eda", layout.EDA),
    ("releases", layout.RELEASES),
]
SCHEME_FILES = {"architecture.json", "scheme-lock.json"}
STR_MAP = [
    ("baseline/design/design.json", layout.DESIGN + "/design.json"),
    ("baseline/design/design-lock.json", layout.DESIGN + "/design-lock.json"),
    ("baseline/design/authorization.json", layout.DESIGN + "/authorization.json"),
    ("baseline/design/architecture.json", layout.SCHEME + "/architecture.json"),
    ("baseline/design/scheme-lock.json", layout.SCHEME + "/scheme-lock.json"),
    ("baseline/requirement", layout.REQ),
    ("baseline/decisions", layout.DEC),
    ("baseline/design", layout.DESIGN),
    ("evidence/refs", layout.REFS),
    ("evidence/research", layout.RESEARCH),
    ("tasks/", layout.TASKS + "/"),
] + [(f"stages/{s}", f"{layout.STAGES}/{layout.stage_dirname(s)}")
     for s in layout.STAGE_ORDER]


def rewrite(obj):
    if isinstance(obj, dict):
        return {k: rewrite(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [rewrite(v) for v in obj]
    if isinstance(obj, str):
        for old, new in STR_MAP:
            obj = obj.replace(old, new)
        return obj
    return obj


def migrate(board: Path) -> dict:
    if (board / layout.BASELINE).exists():
        raise SystemExit("新布局已存在，中止（幂等保护）")
    moved = []
    for old, new in DIR_MAP:
        src, dst = board / old, board / new
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            moved.append(f"{old} -> {new}")
    # baseline/design 拆分：方案锁区 vs 设计锁区
    src = board / "baseline" / "design"
    if src.exists():
        for p in sorted(src.iterdir()):
            dst_dir = board / (layout.SCHEME if p.name in SCHEME_FILES else layout.DESIGN)
            dst_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(dst_dir / p.name))
            moved.append(f"baseline/design/{p.name} -> {dst_dir.relative_to(board)}/{p.name}")
        src.rmdir()
    (board / "baseline").rmdir()
    (board / "evidence").rmdir()
    # 任务子目录与阶段编号
    for td in (board / layout.TASKS).iterdir():
        if not td.is_dir():
            continue
        for old, new in [("stages", layout.STAGES), ("build", layout.BUILD),
                         ("review", layout.REVIEW), ("journal", layout.JOURNAL)]:
            if (td / old).exists():
                shutil.move(str(td / old), str(td / new))
                moved.append(f"{td.name}/{old} -> {new}")
        for s in layout.STAGE_ORDER:
            if (td / layout.STAGES / s).exists():
                shutil.move(str(td / layout.STAGES / s),
                            str(td / layout.STAGES / layout.stage_dirname(s)))
        for old, new in [("task.json", layout.TASK_FILE), ("state.json", layout.STATE_FILE)]:
            if (td / old).exists():
                shutil.move(str(td / old), str(td / new))
    shutil.move(str(board / "board.json"), str(board / layout.BOARD_FILE))
    # JSON 内相对路径重写 + 元数据脱题库
    rewritten = 0
    for p in board.rglob("*.json"):
        obj = json.loads(p.read_text(encoding="utf-8"))
        new = rewrite(obj)
        if p.name == layout.BOARD_FILE:
            new["eda_path"] = layout.EDA + "/"
            new["name"] = new.get("name", "").replace("（愿望探针c7升级版）", "（愿望探针）")
        if p.name == layout.TASK_FILE:
            new["goal"] = new.get("goal", "").replace("（愿望探针c7升级版）", "（愿望探针）")
        if new != obj:
            p.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            rewritten += 1
    return {"moved": moved, "json_rewritten": rewritten}


if __name__ == "__main__":
    print(json.dumps(migrate(Path(sys.argv[1])), ensure_ascii=False, indent=2))