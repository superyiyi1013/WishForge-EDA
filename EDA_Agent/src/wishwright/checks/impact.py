"""ID 链影响分析器（P8 核心）：沿 需求→决策→模块/器件→网络 遍历受影响对象。

确定性脚本，不靠模型通读整板。输入变更 ID（R-x / D-x），输出最小受影响集合与重入阶段。
只读 baseline 真相；未涉及对象不得进入返工范围。

ITER-02 吸收历史研究「变更按影响重审」矩阵（eda-agent 2026-12-02 五阶段验收规格）：
每个受影响域给出应回退的节点、需重过的门与复查要点；总原则是回到最早受影响决定，
只更新受影响的设计与证据（earliest_stage）。
"""
from pathlib import Path

from ..artifacts import store
from .. import layout

# (受影响域, 回退节点, 须重过的门, 复查要点)
REVIEW_POLICY = (
    ("requirements", "P1", "H1", "需求/验收门槛变更：重过 H1 冻结基线，复查依赖该需求的方案、设计与验收证据"),
    ("decisions", "P2", "H2S", "决策（拓扑/器件/工况）变更：重算受影响指标，回方案锁重过 H2S"),
    ("modules", "P4", "H4", "模块实现变更：重做受影响设计，重签设计锁并重过 H4"),
    ("devices", "P4", "H4", "器件变更：复核引脚/封装/证据链，重过 H4 后重跑受影响检查"),
    ("nets", "P5", "H4", "电气连接变更：已审图/锁失效，重过 H4 后重跑 P5 回读零差"),
)
_STAGE_RANK = {"P1": 1, "P2": 2, "P3": 3, "P4": 4, "P5": 5, "P6": 6, "P7": 7, "P8": 8}


def _load_decisions(board: Path) -> list:
    ddir = board / layout.DEC
    out = []
    if ddir.exists():
        for p in sorted(ddir.glob("*.json")):
            out.append(store.read_json(p))
    return out


def analyze(board: Path, changed_ids: list[str]) -> dict:
    decisions = _load_decisions(board)
    design_path = board / layout.DESIGN / "design.json"
    design = store.read_json(design_path) if design_path.exists() else {}
    req_lock_path = board / layout.REQ / "requirement-lock.json"
    req_ids = set((store.read_json(req_lock_path) if req_lock_path.exists() else {}).get("metric_ids", []))
    dec_by_id = {d["decision_id"]: d for d in decisions}
    known = req_ids | set(dec_by_id)
    errors = [f"变更 ID 不存在于需求锁或决策账本: {c}" for c in changed_ids if c not in known]

    affected = {"requirements": [], "decisions": [], "modules": [], "nets": [], "devices": []}
    hit_dec: set[str] = set()
    for c in changed_ids:
        if c in req_ids:
            affected["requirements"].append(c)
            hit_dec.update(d["decision_id"] for d in decisions if c in d.get("requirement_refs", []))
        elif c in dec_by_id:
            hit_dec.add(c)
    affected["decisions"] = sorted(hit_dec)

    modules: set[str] = set()
    devices: set[str] = set()
    net_names = {n["net"] for n in design.get("expected_netlist", []) if isinstance(n, dict)}
    direct_nets: set[str] = set()
    for did in hit_dec:
        for obj in dec_by_id[did].get("affects", []):
            if obj.startswith("M-"):
                modules.add(obj)
            elif obj in net_names:
                direct_nets.add(obj)
            else:
                devices.add(obj)  # 其余按器件 refdes 处理
    nets = direct_nets | {n["net"] for n in design.get("expected_netlist", [])
                          if isinstance(n, dict) and hit_dec & set(n.get("decision_refs", []))}
    # 网络上的器件连带受影响
    for n in design.get("expected_netlist", []):
        if isinstance(n, dict) and n.get("net") in nets:
            for pin in n.get("pins", []):
                devices.add(pin.get("device"))
    affected["modules"] = sorted(modules)
    affected["nets"] = sorted(nets)
    affected["devices"] = sorted(d for d in devices if d)

    stages = set()
    if affected["requirements"]:
        stages.add("P1")
    if affected["decisions"]:
        stages.add("P2")
    if affected["modules"] or affected["devices"]:
        stages.add("P4")
    if affected["nets"]:
        stages.add("P5")
    if affected["devices"]:
        stages.add("P6")
    recheck = [{"scope": scope, "return_to": stage, "gate": gate, "note": note}
               for scope, stage, gate, note in REVIEW_POLICY if affected[scope]]
    earliest = None
    if recheck:
        earliest = min((r["return_to"] for r in recheck), key=lambda s: _STAGE_RANK.get(s, 99))
    return {"changed_ids": list(changed_ids), "affected": affected,
            "stages": sorted(stages), "earliest_stage": earliest,
            "recheck": recheck, "errors": errors}