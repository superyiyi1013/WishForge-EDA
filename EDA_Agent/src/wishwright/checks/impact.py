"""ID 链影响分析器（P8 核心）：沿 需求→决策→模块/器件→网络 遍历受影响对象。

确定性脚本，不靠模型通读整板。输入变更 ID（R-x / D-x），输出最小受影响集合与重入阶段。
只读 baseline 真相；未涉及对象不得进入返工范围。
"""
from pathlib import Path

from ..artifacts import store


def _load_decisions(board: Path) -> list:
    ddir = board / "baseline" / "decisions"
    out = []
    if ddir.exists():
        for p in sorted(ddir.glob("*.json")):
            out.append(store.read_json(p))
    return out


def analyze(board: Path, changed_ids: list[str]) -> dict:
    decisions = _load_decisions(board)
    design_path = board / "baseline" / "design" / "design.json"
    design = store.read_json(design_path) if design_path.exists() else {}
    req_lock_path = board / "baseline" / "requirement" / "requirement-lock.json"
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
    return {"changed_ids": list(changed_ids), "affected": affected,
            "stages": sorted(stages), "errors": errors}