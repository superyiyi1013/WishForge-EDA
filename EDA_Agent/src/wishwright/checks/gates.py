"""权限门与 baseline 合并。H4 是唯一 EDA 写入授权点；全自动按授权信封。

baseline 是唯一真相：任务运行时只读，合并只发生在过门时。
门返回统一状态：merged / awaiting_confirm / rejected / blocked。
- 交互门无用户答复不合并（集中确认单）；全自动按推荐值落定并记录假设。
- H2R 与仿真签认任何模式不自动豁免。
- H5 要求 release 实体 + saved-export 通过 + 四态报告，快照不得冒充交付。
信封区分板级成本（BOM）与模型调用成本，二者不得混用。
"""
from pathlib import Path

from .. import layout

from ..artifacts import store
from ..paths import rel_to_board
from ..checks import contract, metrics_evidence
from ..runtime import workflows

KNOWN_STAGES = set(workflows.load_stages()["stages"])


def _baseline(board: Path) -> Path:
    return board / layout.BASELINE


def requirement_lock(board: Path):
    p = board / layout.REQ / "requirement-lock.json"
    return store.read_json(p) if p.exists() else None


def scheme_lock(board: Path):
    p = board / layout.SCHEME / "scheme-lock.json"
    return store.read_json(p) if p.exists() else None


def design_lock(board: Path):
    p = board / layout.DESIGN / "design-lock.json"
    return store.read_json(p) if p.exists() else None


def authorization(board: Path):
    p = board / layout.DESIGN / "authorization.json"
    return store.read_json(p) if p.exists() else None


def _confirmation(gate: str, questions: list) -> dict:
    return {"gate": gate, "questions": questions, "answers": [], "auto_resolved": False}


def _mark_stale_downstream(board: Path, versions: dict) -> list:
    """锁版本递增 → 依赖旧版本的下游工作包标记待重算（§5.3 仿真回环）。

    F-13：方案锁与设计锁同权传播；只看 scheme 会漏掉设计修订后的旧输入工作包。
    versions 形如 {"scheme": 2} 或 {"design": 2}。
    """
    from ..runtime import state as st
    b = store.read_json(layout.board_file(board))
    task_id = b.get("active_task")
    if not task_id or not layout.state_file(board, task_id).exists():
        return []
    state = st.load_state(board, task_id)
    marked = []
    for wp in state.get("work_packages", []):
        iv = wp.get("input_versions", {})
        hit = [k for k, v in versions.items()
               if iv.get(k) is not None and iv[k] < v]
        if hit and wp.get("status") in ("pending", "running", "pass"):
            wp["status"] = "stale"
            marked.append(wp["wp_id"])
    if marked:
        st.mark_stale(state, marked)
        desc = "/".join(f"{k}锁 v{v}" for k, v in versions.items())
        st.transition(state, state["stage"], "blocked",
                      next_action=f"{desc}：重派受影响工作包",
                      blocked_reason="上游修订，下游产物待重算")
        st.save_state(board, task_id, state)
    return marked


def h1(board: Path, requirement: dict, auto: bool = False, answers=None) -> dict:
    """需求冻结：退出判据脚本可查（指标齐全/ID 唯一/矛盾清零或显式豁免）。"""
    errs = contract.validate(requirement, contract.load_schema("requirement"))
    if errs:
        return {"status": "rejected", "errors": errs}
    ids = [m["id"] for m in requirement["metrics"]]
    if len(ids) != len(set(ids)):
        return {"status": "rejected", "errors": ["指标 ID 重复，违反稳定 ID 纪律"]}
    # ITER-02（F-27）：must 指标必须带结构化验收项 checks，冻结时一并签认
    chk_errs = metrics_evidence.validate_requirement_checks(requirement)
    if chk_errs:
        return {"status": "rejected", "errors": chk_errs}
    open_c = [c for c in requirement.get("contradictions", []) if c.get("status") == "open"]
    if open_c:
        return {"status": "rejected", "errors": [f"矛盾未裁决: {c['id']}" for c in open_c]}
    if not auto and not answers:
        return {"status": "awaiting_confirm", "confirmation": _confirmation("H1", [
            {"question": "确认关键指标、矛盾裁决、nonGoals 与验收口径",
             "recommendation": "按 requirement.json 推荐值落定",
             "default": "推荐值落定并逐条记录假设",
             "impact": "冻结后方案与电路据此展开，改动需重过 H1"}])}
    req_dir = board / layout.REQ
    store.write_json(req_dir / "requirement.json", requirement)
    lock = {
        "status": "merged",
        "version": requirement.get("version", 1),
        "hash": store.sha256_file(req_dir / "requirement.json"),
        "metric_ids": ids,
        "must_ids": [m["id"] for m in requirement["metrics"] if m["kind"] == "must"],
        "check_ids": [c["check_id"] for c in metrics_evidence.frozen_checks(requirement)],
        "auto_resolved": auto,
        "answers": answers or [],
    }
    store.write_json(req_dir / "requirement-lock.json", lock)
    return lock


def h2s(board: Path, scheme: dict, auto: bool = False, answers=None) -> dict:
    """方案确认：每必需指标有归属模块；预算分配闭合；版本化方案锁 + 下游待重算。"""
    req = requirement_lock(board)
    if req is None:
        return {"status": "rejected", "reason": "缺需求锁（H1 未过），方案不得冻结"}
    errs = contract.validate(scheme, contract.load_schema("scheme"))
    if errs:
        return {"status": "rejected", "errors": errs}
    arch = scheme["architecture"]
    covered = set()
    for m in arch["modules"]:
        covered.update(m.get("requirement_refs", []))
    must = set(req.get("must_ids", req.get("metric_ids", [])))
    missing = sorted(must - covered)
    if missing:
        return {"status": "rejected", "missing": missing, "reason": "必需指标无归属模块"}
    budget = arch["budget"]
    allocs = budget.get("allocations", [])
    if allocs:
        for field in ("cost_cny", "power_w", "area_cm2"):
            if field in budget:
                total = sum(a.get(field, 0) for a in allocs)
                if total > budget[field]:
                    return {"status": "rejected",
                            "reason": f"预算不闭合: {field} 分配 {total} > 总额 {budget[field]}"}
    if not auto and not answers:
        return {"status": "awaiting_confirm", "confirmation": _confirmation("H2S", [
            {"question": "确认板尺寸推荐、成本档、层数工艺与关键技术路线取舍",
             "recommendation": str(arch.get("board_size_recommendation", {})),
             "default": "推荐值落定并记录假设",
             "impact": "方案锁版本递增，依赖旧版本的下游工作包待重算"}])}
    des_dir = board / layout.SCHEME
    store.write_json(des_dir / "architecture.json", arch)
    prev = scheme_lock(board)
    version = (prev["version"] + 1) if prev else 1
    lock = {"status": "merged", "version": version,
            "hash": store.sha256_file(des_dir / "architecture.json"),
            "auto_resolved": auto, "answers": answers or []}
    store.write_json(des_dir / "scheme-lock.json", lock)
    lock["stale_marked"] = _mark_stale_downstream(board, {"scheme": version})
    return lock


def h4(board: Path, design: dict, envelope: dict | None = None, auto: bool = False,
       answers=None, scope: str = "schematic+pcb") -> dict:
    """设计锁 + 写入授权。唯一 EDA 写入授权点。auto 按信封预授权，超信封暂停。"""
    req = requirement_lock(board)
    sch = scheme_lock(board)
    if req is None or sch is None:
        return {"status": "rejected", "reason": "缺需求锁或方案锁，H4 不得合并"}
    errs = contract.validate(design, contract.load_schema("design"))
    if errs:
        return {"status": "rejected", "errors": errs}
    if design.get("scheme_version") is not None and design["scheme_version"] != sch["version"]:
        return {"status": "rejected", "reason": "设计引用的方案版本与方案锁不一致，需重算"}
    budget = design.get("architecture", {}).get("budget", {})
    size = design.get("architecture", {}).get("board_size_recommendation", {})
    action = {"board_cost_cny": budget.get("cost_cny"), "layers": budget.get("layers"),
              "size_x_cm": size.get("x_cm"), "size_y_cm": size.get("y_cm")}
    if auto:
        allows, why = envelope_allows(envelope or {}, action)
        if not allows:
            return {"status": "blocked", "reason": f"超信封: {why}"}
    elif not answers:
        return {"status": "awaiting_confirm", "confirmation": _confirmation("H4", [
            {"question": "确认写入范围与破坏性动作清单",
             "recommendation": f"scope={scope}，破坏性动作默认禁止",
             "default": "不写入",
             "impact": "H4 是唯一 EDA 写入授权点，授权后执行器方可施工"}])}
    des_dir = board / layout.DESIGN
    store.write_json(des_dir / "design.json", design)
    new_hash = store.sha256_file(des_dir / "design.json")
    prev = design_lock(board)
    # F-14：锁版本=单调合并计数（内容变即递增），不再信任文件 version 字段；
    # 文件 version 仅作下限，修订链漏改字段也不会让锁停摆。
    if prev is None:
        version = 1
    elif prev.get("hash") != new_hash:
        version = prev["version"] + 1
    else:
        version = prev["version"]
    version = max(version, int(design.get("version", 1)))
    lock = {"version": version, "hash": new_hash,
            "requirement_hash": req.get("hash"), "scheme_version": sch.get("version")}
    store.write_json(des_dir / "design-lock.json", lock)
    auth = {"status": "merged", "gate": "H4", "scope": scope, "design_version": lock["version"],
            "envelope": envelope or {}, "auto_preauthorized": auto,
            "destructive_allowed": bool((envelope or {}).get("destructive_allowed", False)),
            "answers": answers or []}
    store.write_json(des_dir / "authorization.json", auth)
    auth["stale_marked"] = _mark_stale_downstream(board, {"design": version})
    return auth


def h2r(board: Path, request: dict, answers=None) -> dict:
    """外部参考获取/登录/许可：任何模式不自动豁免，必须人工答复。"""
    if not answers:
        return {"status": "awaiting_confirm", "confirmation": _confirmation("H2R", [
            {"question": f"外部获取许可：{request.get('action', '')}（{request.get('source', '')}）",
             "recommendation": "人工确认来源合法性与许可条款",
             "default": "不获取",
             "impact": "登录/许可不自动豁免，未确认不得抓取"}])}
    refs = board / layout.REFS
    n = len(list(refs.glob("H2R-*.json"))) + 1
    rec = {"status": "approved", "gate": "H2R", "request": request,
           "answers": answers, "authorized_scope": "reference_only"}
    store.write_json(refs / f"H2R-{n:02d}.json", rec)
    return rec


def h5(board: Path, release_dir: Path, report: dict, auto: bool = False, answers=None) -> dict:
    """交付验收：release 实体 + saved-export 通过 + 四态报告 + 验收范围声明。"""
    release_dir = Path(release_dir)
    errs = contract.validate(report, contract.load_schema("final_report"))
    if errs:
        return {"status": "rejected", "errors": errs}
    if not release_dir.exists() or not (release_dir / "manifest.json").exists():
        return {"status": "rejected", "reason": "release 目录或 manifest 不存在，不得前移基线指针"}
    se = report["saved_export"]
    if se.get("state") != "passed" or not se.get("hash"):
        return {"status": "rejected", "reason": "saved-export 未通过或缺哈希，快照不得冒充交付"}
    waivers = {w["item"] for w in report.get("waivers", [])}
    unwaived = [c["item"] for c in report["checks"]
                if c["state"] == "failed" and c["item"] not in waivers]
    if unwaived:
        return {"status": "rejected", "reason": f"失败项未书面豁免: {unwaived}"}
    if not auto and not answers:
        return {"status": "awaiting_confirm", "confirmation": _confirmation("H5", [
            {"question": "确认终验报告、发布与未执行项",
             "recommendation": report.get("acceptance_scope", ""),
             "default": "不发布",
             "impact": "发布后基线指针前移，旧 release 保留可回看"}])}
    board_json = store.read_json(layout.board_file(board))
    board_json["baseline_version"] = board_json.get("baseline_version", 0) + 1
    store.write_json(layout.board_file(board), board_json)
    rec = {"status": "merged", "gate": "H5", "release": rel_to_board(release_dir, board),
           "report": report, "baseline_version": board_json["baseline_version"]}
    store.write_json(_baseline(board) / "release-pointer.json", rec)
    return rec


def _stage_passed(state, stage: str) -> bool:
    return bool(state) and any(w.get("stage") == stage and w.get("status") == "pass"
                               for w in state.get("work_packages", []))


def check_prereq(board: Path, stage: str, state=None, input_versions=None) -> tuple[bool, str]:
    """前置门：不满足拒派。阶段集合以 stages.yaml 为单源。"""
    if stage not in KNOWN_STAGES:
        return False, f"未知阶段: {stage}"
    if stage in ("P2", "P3", "P4"):
        if requirement_lock(board) is None:
            return False, "缺需求锁（H1 未过），拒派"
        if stage in ("P3", "P4"):
            sch = scheme_lock(board)
            if sch is None:
                return False, "缺方案锁（H2S 未过），拒派"
            if input_versions and input_versions.get("scheme") is not None \
                    and input_versions["scheme"] != sch["version"]:
                return False, f"方案锁版本不匹配（当前 v{sch['version']}，工作包 v{input_versions['scheme']}），拒派"
    if stage == "P5":
        dl, auth = design_lock(board), authorization(board)
        if dl is None or auth is None:
            return False, "缺设计锁或 H4 授权，拒派写入"
        req, sch = requirement_lock(board), scheme_lock(board)
        if dl.get("requirement_hash") and req and dl["requirement_hash"] != req["hash"]:
            return False, "设计锁与需求锁不一致，需重过 H4"
        if dl.get("scheme_version") is not None and sch and dl["scheme_version"] != sch["version"]:
            return False, "设计锁与方案锁版本不一致，需重过 H4"
    if stage == "P6":
        if not _stage_passed(state, "P5"):
            return False, "缺原理图基线（P5 未通过），拒派布局布线"
    if stage == "P7":
        if not _stage_passed(state, "P5") or not _stage_passed(state, "P6"):
            return False, "缺 P5/P6 通过记录，拒派交付"
    if stage == "P8":
        b = store.read_json(layout.board_file(board))
        if b.get("baseline_version", 0) < 1 or not (_baseline(board) / "release-pointer.json").exists():
            return False, "缺已发布 release，拒派改版"
    return True, ""


def envelope_allows(envelope: dict, action: dict) -> tuple[bool, str]:
    """全自动模式边界：板级成本/模型成本分账，超信封暂停；外部获取永不自动豁免。"""
    if not envelope:
        return False, "无授权信封，需用户确认"
    cost = action.get("board_cost_cny")
    if cost is not None and cost > envelope.get("board_cost_cap_cny", float("inf")):
        return False, "超板级成本上限"
    mcost = action.get("model_cost_cny")
    if mcost is not None and mcost > envelope.get("model_cost_cap_cny", float("inf")):
        return False, "超模型调用成本上限"
    layers = action.get("layers")
    if layers is not None and layers > envelope.get("max_layers", 6):
        return False, "超层数上限"
    size = envelope.get("board_size_max_cm") or {}
    for ax in ("x", "y"):
        v = action.get(f"size_{ax}_cm")
        cap = size.get(f"{ax}_cm")
        if v is not None and cap is not None and v > cap:
            return False, "超板尺寸范围"
    if action.get("destructive") and not envelope.get("destructive_allowed"):
        return False, "破坏性动作未授权"
    if action.get("out_of_scope"):
        return False, "超范围边界"
    if action.get("external_fetch"):
        return False, "外部获取需 H2R 人工确认，不自动豁免"
    return True, ""