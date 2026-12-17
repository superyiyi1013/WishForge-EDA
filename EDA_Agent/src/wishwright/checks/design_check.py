"""设计语义检查：控制链五问完整且到达执行器、器件证据官方库可溯源、保护矩阵完整。

三路分流（Buck 数字闭环为首个样例，00-codex §5.3/§6.4）：
- 断链/仅显示/保护缺项/引用断裂 → return_upstream（定向退回，不整板重做）
- 链完整但缺器件证据 → verify_gap（只派查证补证据）
- 齐全 → pass
结构畸形由契约校验先行拦截；本模块对非 dict 元素防御性跳过，不崩溃。
"""

REQUIRED_STEPS = {"sense", "compare", "compute", "actuate", "resample"}
REQUIRED_FAULTS = {"overcurrent", "overvoltage", "short", "overtemp"}


def _chain_status(design: dict) -> tuple[bool, list]:
    cc = design.get("control_chain") or {}
    if not cc.get("required"):
        return True, []  # 非闭环工程不要求
    links = [l for l in (cc.get("links") or []) if isinstance(l, dict)]
    steps = {l.get("step") for l in links}
    problems = []
    missing = sorted(REQUIRED_STEPS - steps)
    if missing:
        problems.append(f"控制链五问缺步骤: {missing}")
    act = [l for l in links if l.get("step") == "actuate" and l.get("actuator") and l.get("net")]
    if not act:
        problems.append("数字修正量未到达执行器网络（仅显示或断链）")
    sense = [l.get("net") for l in links if l.get("step") == "sense"]
    resample = [l.get("net") for l in links if l.get("step") == "resample"]
    if sense and resample and sense[0] != resample[0]:
        problems.append("再取样点与采样点不一致")
    return not problems, problems


def _protection_status(design: dict) -> tuple[str, list]:
    pm = [p for p in (design.get("protection_matrix") or []) if isinstance(p, dict)]
    cc_required = (design.get("control_chain") or {}).get("required")
    if not pm and not cc_required:
        return "not_applicable", []
    rows = {p.get("fault"): p for p in pm}
    problems = []
    missing = sorted(REQUIRED_FAULTS - set(rows))
    if missing:
        problems.append(f"保护缺项: {missing}")
    empty = [f for f, p in rows.items()
             if not p.get("detect") or not p.get("shutdown")
             or not isinstance(p.get("auto_recovery"), bool)]
    if empty:
        problems.append(f"保护项缺检测/关断/恢复声明: {empty}")
    return ("ok" if not problems else "incomplete"), problems


def _devices_missing_evidence(design: dict) -> list[str]:
    missing = []
    for d in design.get("devices") or []:
        if not isinstance(d, dict):
            continue
        if not d.get("lib_id") or not d.get("evidence_ref"):
            missing.append(d.get("refdes", "?"))
    return missing


def check_design(design: dict, requirement_ids: set[str] | None = None) -> dict:
    checks = []

    chain_ok, chain_problems = _chain_status(design)
    checks.append({"check": "control_chain_five_questions", "ok": chain_ok,
                   "problems": chain_problems})

    prot_state, prot_problems = _protection_status(design)
    checks.append({"check": "protection_matrix_complete",
                   "ok": prot_state in ("ok", "not_applicable"),
                   "state": prot_state, "problems": prot_problems})

    missing = _devices_missing_evidence(design)
    checks.append({"check": "device_evidence_traceable", "ok": not missing, "missing": missing})

    refs_ok = True
    if requirement_ids is not None:
        bad = [r for r in design.get("requirement_refs", []) if r not in requirement_ids]
        refs_ok = not bad
        checks.append({"check": "requirement_refs_exist", "ok": refs_ok, "bad": bad})

    if not chain_ok:
        return {"status": "return_upstream", "checks": checks, "unresolved": [],
                "gap": {"field": "control_chain", "reason": "; ".join(chain_problems),
                        "responsible": "P2/P4", "keep": "其余模块工作保留"}}
    if not refs_ok:
        return {"status": "return_upstream", "checks": checks, "unresolved": [],
                "gap": {"field": "requirement_refs", "reason": "引用了不存在的需求 ID",
                        "responsible": "P4"}}
    if prot_state == "incomplete":
        return {"status": "return_upstream", "checks": checks, "unresolved": [],
                "gap": {"field": "protection_matrix", "reason": "; ".join(prot_problems),
                        "responsible": "P4", "keep": "其余模块工作保留"}}
    if missing:
        return {"status": "verify_gap", "checks": checks, "unresolved": [],
                "gap": {"field": "device_evidence", "missing": missing,
                        "reason": "器件缺官方库标识或证据引用",
                        "action": "只派查证任务补齐来源后重校验"}}
    return {"status": "pass", "checks": checks, "unresolved": [], "gap": None}