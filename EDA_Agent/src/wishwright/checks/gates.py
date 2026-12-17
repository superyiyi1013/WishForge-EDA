"""权限门与 baseline 合并。H4 是唯一 EDA 写入授权点；全自动按授权信封。

baseline 是唯一真相：任务运行时只读，合并只发生在过门时。
"""
from pathlib import Path

from ..artifacts import store
from ..paths import rel_to_board


def _baseline(board: Path) -> Path:
    return board / "baseline"


def requirement_lock(board: Path):
    p = _baseline(board) / "requirement" / "requirement-lock.json"
    return store.read_json(p) if p.exists() else None


def scheme_lock(board: Path):
    p = _baseline(board) / "design" / "scheme-lock.json"
    return store.read_json(p) if p.exists() else None


def design_lock(board: Path):
    p = _baseline(board) / "design" / "design-lock.json"
    return store.read_json(p) if p.exists() else None


def authorization(board: Path):
    p = _baseline(board) / "design" / "authorization.json"
    return store.read_json(p) if p.exists() else None


def h1(board: Path, requirement: dict, auto: bool = False, answers=None) -> dict:
    """需求冻结：合并 requirement 入 baseline，生成锁。"""
    req_dir = _baseline(board) / "requirement"
    store.write_json(req_dir / "requirement.json", requirement)
    lock = {
        "version": requirement.get("version", 1),
        "hash": store.sha256_file(req_dir / "requirement.json"),
        "metric_ids": [m["id"] for m in requirement.get("metrics", [])],
        "auto_resolved": auto,
        "answers": answers or [],
    }
    store.write_json(req_dir / "requirement-lock.json", lock)
    return lock


def h2s(board: Path, scheme: dict, auto: bool = False, answers=None) -> dict:
    """方案确认：合并架构入 baseline，生成方案锁（版本化）。"""
    des_dir = _baseline(board) / "design"
    store.write_json(des_dir / "architecture.json", scheme.get("architecture", scheme))
    prev = scheme_lock(board)
    version = (prev["version"] + 1) if prev else 1
    lock = {"version": version, "hash": store.sha256_file(des_dir / "architecture.json"),
            "auto_resolved": auto, "answers": answers or []}
    store.write_json(des_dir / "scheme-lock.json", lock)
    return lock


def h4(board: Path, design: dict, envelope: dict | None = None, auto: bool = False,
       answers=None, scope: str = "schematic+pcb") -> dict:
    """设计锁 + 写入授权。唯一 EDA 写入授权点。auto 模式按信封预授权。"""
    des_dir = _baseline(board) / "design"
    store.write_json(des_dir / "design.json", design)
    lock = {"version": design.get("version", 1), "hash": store.sha256_file(des_dir / "design.json"),
            "requirement_hash": (requirement_lock(board) or {}).get("hash"),
            "scheme_version": (scheme_lock(board) or {}).get("version")}
    store.write_json(des_dir / "design-lock.json", lock)
    auth = {"gate": "H4", "scope": scope, "design_version": lock["version"],
            "envelope": envelope or {}, "auto_preauthorized": auto,
            "destructive_allowed": bool((envelope or {}).get("destructive_allowed", False)),
            "answers": answers or []}
    store.write_json(des_dir / "authorization.json", auth)
    return auth


def h5(board: Path, release_dir: Path, report: dict) -> dict:
    """交付验收：前移基线指针，记录 release。"""
    board_json = store.read_json(board / "board.json")
    board_json["baseline_version"] = board_json.get("baseline_version", 0) + 1
    store.write_json(board / "board.json", board_json)
    rec = {"gate": "H5", "release": rel_to_board(release_dir, board), "report": report,
           "baseline_version": board_json["baseline_version"]}
    store.write_json(_baseline(board) / "release-pointer.json", rec)
    return rec


def check_prereq(board: Path, stage: str) -> tuple[bool, str]:
    """前置门：不满足拒派。"""
    if stage in ("P2", "P3", "P4"):
        if requirement_lock(board) is None:
            return False, "缺需求锁（H1 未过），拒派"
        if stage in ("P3", "P4") and scheme_lock(board) is None:
            return False, "缺方案锁（H2S 未过），拒派"
    if stage == "P5":
        if design_lock(board) is None or authorization(board) is None:
            return False, "缺设计锁或 H4 授权，拒派写入"
    if stage == "P7":
        if design_lock(board) is None:
            return False, "缺设计锁，拒派交付"
    return True, ""


def envelope_allows(envelope: dict, action: dict) -> tuple[bool, str]:
    """全自动模式：超信封暂停。"""
    if not envelope:
        return False, "无授权信封，需用户确认"
    cost = action.get("cost_cny")
    if cost is not None and cost > envelope.get("cost_cap_cny", float("inf")):
        return False, "超成本上限"
    layers = action.get("layers")
    if layers is not None and layers > envelope.get("max_layers", 6):
        return False, "超层数上限"
    if action.get("destructive") and not envelope.get("destructive_allowed"):
        return False, "破坏性动作未授权"
    if action.get("out_of_scope"):
        return False, "超范围边界"
    return True, ""