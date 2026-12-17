"""设计语义检查：控制链是否到达执行器、器件证据是否带官方库来源、需求引用是否存在。

三路分流（Buck 数字闭环为首个样例）：
- 断链/仅显示 → return_upstream（定向退回方案或电路）
- 链完整但缺器件证据 → verify_gap（只派查证补证据）
- 齐全 → pass
"""


def _chain_reaches_actuator(design: dict) -> bool:
    cc = design.get("control_chain") or {}
    if not cc.get("required"):
        return True  # 非闭环工程不要求
    links = cc.get("links") or []
    for ln in links:
        if ln.get("step") == "actuate" and ln.get("actuator") and ln.get("net"):
            return True
    return False


def _devices_missing_evidence(design: dict) -> list[str]:
    missing = []
    for d in design.get("devices") or []:
        if not d.get("lib_id") or not d.get("evidence_ref"):
            missing.append(d.get("refdes", "?"))
    return missing


def check_design(design: dict, requirement_ids: set[str] | None = None) -> dict:
    checks = []
    unresolved = []

    chain_ok = _chain_reaches_actuator(design)
    checks.append({"check": "control_chain_reaches_actuator", "ok": chain_ok})

    missing = _devices_missing_evidence(design)
    checks.append({"check": "device_evidence_traceable", "ok": not missing, "missing": missing})

    refs_ok = True
    if requirement_ids is not None:
        bad = [r for r in design.get("requirement_refs", []) if r not in requirement_ids]
        refs_ok = not bad
        checks.append({"check": "requirement_refs_exist", "ok": refs_ok, "bad": bad})

    prot = design.get("protection_matrix") or []
    faults = {p.get("fault") for p in prot}
    need = {"overcurrent", "overvoltage", "short", "overtemp"}
    if not need.issubset(faults):
        unresolved.append({"item": "protection_matrix", "missing": sorted(need - faults)})
    checks.append({"check": "protection_matrix_complete", "ok": need.issubset(faults)})

    if not chain_ok:
        return {"status": "return_upstream", "checks": checks, "unresolved": unresolved,
                "gap": {"field": "control_chain", "reason": "采样未到达执行器（仅显示或断链）",
                        "responsible": "P2/P4", "keep": "其余模块工作保留"}}
    if not refs_ok:
        return {"status": "return_upstream", "checks": checks, "unresolved": unresolved,
                "gap": {"field": "requirement_refs", "reason": "引用了不存在的需求 ID",
                        "responsible": "P4"}}
    if missing:
        return {"status": "verify_gap", "checks": checks, "unresolved": unresolved,
                "gap": {"field": "device_evidence", "missing": missing,
                        "reason": "器件缺官方库标识或证据引用", "action": "只派查证任务补齐来源后重校验"}}
    return {"status": "pass", "checks": checks, "unresolved": unresolved, "gap": None}