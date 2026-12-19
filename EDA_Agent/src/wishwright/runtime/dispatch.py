"""派工与接收：前置门拒派、工作包单、契约先行校验、三路分流、过门合并、检查点。

正常派工由本脚本完成；模型只处理例外。产物先提案（tasks/），过门才并入 baseline。
硬化纪律（00-codex §5.3/§6.4/§10）：
- 工作包必须挂需求 ID（偏航防护）；技能版本取自 SKILL.md 单源。
- 方案锁版本不匹配拒派；上游修订后旧产物待重算，不得合并。
- 设计等模型产物先过契约再语义；脚本可降级 pass，不得晋升模型自报失败。
- 接收只认 state 里的工作包；晚到/重复/幽灵接收拒绝；路径以工作包记录为准。
- 每次接收记账；同输入已失败不重复付费；预算耗尽停付费派工。
"""
import re
from pathlib import Path

from ..artifacts import store
from ..checks import contract, design_check, gates, id_chain, metrics_evidence
from ..paths import AGENT_ROOT, rel_to_board, task_dir
from .. import layout
from . import budget, state as st

ROLE_IDS = {p.stem for p in (AGENT_ROOT / "02_agents").glob("*.md")}
WP_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_STATUS_ORDER = {"pass": 0, "verify_gap": 1, "return_upstream": 2, "blocked": 3}


def _skill_version(skill: str):
    p = AGENT_ROOT / "03_skills" / skill / "SKILL.md"
    if not p.exists():
        return None
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.startswith("version:"):
            return line.split(":", 1)[1].strip()
    return "0.0.0"


def _wp_payload(wp: dict) -> dict:
    return {"stage": wp["stage"], "role": wp["role"], "goal": wp["goal"], "skill": wp["skill"],
            "input_versions": wp.get("input_versions", {}),
            "read_slice": wp.get("read_slice", []),
            "requirement_refs": wp.get("requirement_refs", [])}


def make_wp(board: Path, task_id: str, stage: str, role: str, goal: str,
            skill: str, input_versions: dict, expected_output: str,
            read_slice: list | None = None, budget_cap: dict | None = None,
            requirement_refs: list | None = None, skill_version: str | None = None) -> dict:
    state = st.load_state(board, task_id)

    def refuse(reason: str) -> dict:
        st.transition(state, stage if stage in gates.KNOWN_STAGES else state["stage"],
                      "blocked", next_action="补前置", blocked_reason=reason)
        st.save_state(board, task_id, state)
        return {"refused": True, "reason": reason}

    if stage not in gates.KNOWN_STAGES:
        return refuse(f"未知阶段: {stage}")
    if role not in ROLE_IDS:
        return refuse(f"未知角色: {role}（角色卡不存在）")
    ver = skill_version or _skill_version(skill)
    if ver is None:
        return refuse(f"技能不存在: {skill}")
    try:
        contract.load_schema(expected_output)
    except FileNotFoundError:
        return refuse(f"未知输出契约: {expected_output}")
    ok, reason = gates.check_prereq(board, stage, state=state, input_versions=input_versions)
    if not ok:
        return refuse(reason)
    if stage in ("P2", "P3", "P4", "P5", "P6"):
        if not requirement_refs:
            return refuse("工作包必须声明服务的需求 ID（偏航防护）")
        req = gates.requirement_lock(board) or {}
        bad = [r for r in requirement_refs if r not in set(req.get("metric_ids", []))]
        if bad:
            return refuse(f"工作包需求引用不存在: {bad}")
    task = store.read_json(task_dir(board, task_id) / layout.TASK_FILE)
    cap = (task.get("budget") or {}).get("model_cost_cap_cny", float("inf"))
    if budget.spent(board, task_id) >= cap:
        return refuse("预算耗尽：停止付费派工，脚本与本地样例继续")
    payload = {"stage": stage, "role": role, "goal": goal, "skill": skill,
               "input_versions": input_versions, "read_slice": read_slice or [],
               "requirement_refs": requirement_refs or []}
    if budget.has_failed_input(board, task_id, payload):
        return refuse("同输入已失败：补证据/修输入/换方法后再派，不重复付费")

    wp_id = f"{task_id}-{stage}-{len(state['work_packages']) + 1:02d}"
    wp = {"wp_id": wp_id, "task_id": task_id, "stage": stage, "role": role,
          "goal": goal, "input_versions": input_versions, "read_slice": read_slice or [],
          "skill": skill, "skill_version": ver, "expected_output": expected_output,
          "budget_cap": budget_cap or {"model_cost_cap_cny": 0.5},
          "requirement_refs": requirement_refs or []}
    errs = contract.validate(wp, contract.load_schema("work_package"))
    if errs:
        raise ValueError(f"工作包契约不过: {errs}")
    wp_path = layout.stage_dir(board, task_id, stage) / f"{wp_id}.wp.json"
    store.write_json(wp_path, wp)
    state["work_packages"].append({"wp_id": wp_id, "stage": stage, "role": role,
                                   "path": rel_to_board(wp_path, board), "status": "pending",
                                   "input_versions": input_versions,
                                   "requirement_refs": requirement_refs or []})
    st.transition(state, stage, "running", next_action=f"执行 {wp_id}")
    st.save_state(board, task_id, state)
    return {"refused": False, "wp_id": wp_id, "path": str(wp_path)}


def _check_verification(artifact: dict) -> dict:
    errs = contract.validate(artifact, contract.load_schema("verification"))
    if errs:
        return {"status": "return_upstream", "gap": {"field": "contract", "reason": errs}}
    risks = artifact.get("risks", [])
    sim = [r for r in risks if r.get("method") == "simulation"]
    sign = artifact.get("signoff") or {}
    if sim and not sign.get("approved_by"):
        return {"status": "blocked", "gap": None,
                "blocked_reason": "仿真执行条件缺人工签认，任何模式不自动豁免"}
    bad = [r for r in risks if r.get("result") in ("failed", "unsupported") and not r.get("waiver")]
    if bad:
        return {"status": "blocked", "gap": None, "loopback": "P2",
                "blocked_reason": f"方案级风险未通过: {[r['risk_id'] for r in bad]}，回环 P2 修订或书面豁免"}
    rev = artifact.get("scheme_revision")
    if rev:
        return {"status": "return_upstream",
                "gap": {"field": "scheme_revision", "reason": rev.get("summary"),
                        "responsible": "P2", "revision": rev}}
    return {"status": "pass", "gap": None}


def _netdiff_evidence(board: Path) -> dict | None:
    """F-21：P5 出口必须留下读回零差证据（03-tasks/*/02-build/netdiff.json）。"""
    best = None
    for p in sorted((Path(board) / layout.TASKS).glob("*/" + layout.BUILD + "/netdiff.json")):
        try:
            obj = store.read_json(p)
        except Exception:
            continue
        if best is None or obj.get("match"):
            best = obj
        if obj.get("match"):
            return obj
    return best


def _metrics_report(board: Path) -> dict | None:
    """ITER-02（F-27）：P5 出口的指标—证据报告（03-tasks/*/02-build/metrics-report.json）。"""
    for p in sorted((Path(board) / layout.TASKS).glob("*/" + layout.BUILD + "/metrics-report.json")):
        try:
            return store.read_json(p)
        except Exception:
            continue
    return None


def _check_build_plan(board: Path, artifact: dict) -> dict:
    errs = contract.validate(artifact, contract.load_schema("build_plan"))
    if errs:
        return {"status": "return_upstream", "gap": {"field": "contract", "reason": errs}}
    dl, auth = gates.design_lock(board), gates.authorization(board)
    if dl is None or auth is None:
        return {"status": "return_upstream", "gap": {"field": "authorization", "reason": "缺设计锁或 H4 授权"}}
    if artifact.get("design_version") != dl["version"]:
        return {"status": "return_upstream",
                "gap": {"field": "design_version", "reason": "批次计划设计版本与设计锁不一致"}}
    pa = artifact.get("authorization", {})
    if pa.get("gate") != "H4" or pa.get("design_version") != dl["version"]:
        return {"status": "return_upstream",
                "gap": {"field": "authorization", "reason": "批次计划授权记录与 H4 不符"}}
    design = store.read_json(board / layout.DESIGN / "design.json")
    # F-24：网络名统一大写归一后再比（设计侧可能保留 nCE/INTn，客户端/配方侧是大写）
    nets = {str(n.get("net", "")).upper() for n in design.get("expected_netlist", []) if isinstance(n, dict)}
    bad = [n for b in artifact.get("batches", []) for n in b.get("expected_nets", [])
           if str(n).upper() not in nets]
    if bad:
        return {"status": "return_upstream",
                "gap": {"field": "expected_nets", "reason": f"批次引用未声明网络: {bad}"}}
    # F-21：没有读回零差证据不得结案（防"没读回=零差"的假绿）
    nd = _netdiff_evidence(board)
    if nd is None:
        return {"status": "return_upstream",
                "gap": {"field": "netlist_diff", "reason": "缺读回零差证据 netdiff.json（先跑 wf.py netdiff）"}}
    if not nd.get("match"):
        return {"status": "return_upstream",
                "gap": {"field": "netlist_diff", "reason": "读回比对不为零差", "netdiff": nd}}
    # ITER-02（F-27）：指标—证据报告必须机验通过（缺证据/造假 passed 不得结案）
    mr = _metrics_report(board)
    if mr is None:
        return {"status": "return_upstream",
                "gap": {"field": "metrics_evidence",
                        "reason": "缺指标证据报告 metrics-report.json（先跑 wf.py metrics-check）"}}
    ev = metrics_evidence.evaluate(board, mr)
    if not ev["ok"]:
        reason = ev["errors"] or [f"must 检查项 failed: {ev['blocking_failed']}"]
        return {"status": "return_upstream",
                "gap": {"field": "metrics_evidence", "reason": reason,
                        "blocking_failed": ev.get("blocking_failed", []),
                        "summary": ev.get("summary", {})}}
    return {"status": "pass", "gap": None, "metrics_summary": ev.get("summary", {})}


def _contract_only(artifact: dict, schema_name: str) -> dict:
    errs = contract.validate(artifact, contract.load_schema(schema_name))
    if errs:
        return {"status": "return_upstream", "gap": {"field": "contract", "reason": errs}}
    return {"status": "pass", "gap": None}


def accept_result(board: Path, task_id: str, wp_id: str, result: dict,
                  design: dict | None = None, merge_gate: str | None = None,
                  envelope: dict | None = None, auto: bool = False, answers=None) -> dict:
    errs = contract.validate(result, contract.load_schema("result"))
    if errs:
        return {"accepted": False, "errors": errs}
    if not WP_ID_RE.match(wp_id) or result.get("wp_id") != wp_id:
        return {"accepted": False, "reason": "wp_id 非法或与结果不匹配"}
    state = st.load_state(board, task_id)
    entry = next((w for w in state["work_packages"] if w["wp_id"] == wp_id), None)
    if entry is None:
        return {"accepted": False, "reason": "工作包不存在（幽灵接收拒绝）"}
    if entry["status"] not in ("pending", "running", "stale"):
        return {"accepted": False, "reason": "工作包已结案；晚到结果须先核对现场再按新工作包处理"}
    stage = entry["stage"]  # 路径与阶段以工作包记录为准，不信 result.stage
    wp = store.read_json(board / entry["path"])
    routing = {"status": result["status"], "merged": False, "gate": None, "stale": False}
    artifact = design

    sch = gates.scheme_lock(board)
    iv = wp.get("input_versions", {})
    if sch and iv.get("scheme") is not None and iv["scheme"] != sch["version"]:
        routing.update(status="blocked", stale=True,
                       blocked_reason=f"方案锁已升级至 v{sch['version']}，产物待重算，不得合并")
    elif artifact is not None:
        expected = wp.get("expected_output")
        if expected == "design":
            sem = _contract_only(artifact, "design")
            if sem["status"] == "pass":
                req_lock = gates.requirement_lock(board) or {}
                req_ids = set(req_lock.get("metric_ids", []))
                must_ids = set(req_lock.get("must_ids", req_lock.get("metric_ids", [])))
                decs = _load_decisions(board)
                dec_ids = {d["decision_id"] for d in decs}
                ev_ids = _load_evidence_ids(board)
                sem = design_check.check_design(artifact, req_ids)
                chain_errs = id_chain.check_id_chain(artifact, req_ids, dec_ids, ev_ids, decisions=decs)
                routing["id_chain_errors"] = chain_errs
                refs = set(artifact.get("requirement_refs", []))
                uncovered = sorted((set(wp.get("requirement_refs", [])) | must_ids) - refs)
                if uncovered:
                    sem = {"status": "return_upstream",
                           "gap": {"field": "requirement_coverage", "missing": uncovered,
                                   "reason": "工作包/必需需求未被设计覆盖（偏航）", "responsible": stage}}
                elif chain_errs:
                    sem = {"status": "return_upstream",
                           "gap": {"field": "id_chain", "reason": chain_errs, "responsible": stage}}
        elif expected == "verification":
            sem = _check_verification(artifact)
        elif expected == "build_plan":
            sem = _check_build_plan(board, artifact)
        elif expected in ("layout", "requirement", "scheme", "intake", "final_report"):
            sem = _contract_only(artifact, expected)
        else:
            sem = {"status": result["status"], "gap": None}
        # 脚本可降级 pass，不得晋升模型自报的失败
        if _STATUS_ORDER.get(result["status"], 3) > _STATUS_ORDER.get(sem["status"], 0):
            sem = {"status": result["status"],
                   "gap": result.get("gap") or {"field": "model_reported", "reason": result["status"]}}
        routing["status"] = sem["status"]
        routing["design_check"] = sem
        if sem.get("blocked_reason"):
            routing["blocked_reason"] = sem["blocked_reason"]
        if sem.get("loopback"):
            routing["loopback"] = sem["loopback"]

    # 过门合并（仅脚本判 pass 且门与产物类型匹配）
    if routing["status"] == "pass" and merge_gate and artifact is not None and not routing["stale"]:
        expected = wp.get("expected_output")
        g = None
        if merge_gate == "H1" and expected == "requirement":
            g = gates.h1(board, artifact, auto=auto, answers=answers)
        elif merge_gate == "H2S" and expected == "scheme":
            g = gates.h2s(board, artifact, auto=auto, answers=answers)
        elif merge_gate == "H4" and expected == "design":
            g = gates.h4(board, artifact, envelope=envelope, auto=auto, answers=answers)
        elif merge_gate == "H5" and expected == "final_report":
            rd = board / layout.RELEASES / artifact.get("release_ref", "")
            g = gates.h5(board, rd, artifact, auto=auto, answers=answers)
        if g is None:
            routing.update(status="blocked",
                           blocked_reason=f"合并门 {merge_gate} 与产物类型 {expected} 不匹配")
        elif g.get("status") == "merged":
            routing.update(merged=True, gate=merge_gate)
        elif g.get("status") == "awaiting_confirm":
            routing.update(status="blocked", awaiting_confirm=True,
                           blocked_reason="待用户集中确认（交互门无答复不合并）")
        else:
            routing.update(status="blocked",
                           blocked_reason=g.get("reason") or str(g.get("errors")))

    # 记账（模型上报用量如实记录，费用不可核实不冒充扣费）
    failure = None
    if routing["status"] != "pass":
        gap = (routing.get("design_check") or {}).get("gap") or {}
        failure = str(gap.get("field") or routing.get("blocked_reason") or routing["status"])
    budget.record(board, task_id, {"wp_id": wp_id, "input_hash": budget.input_hash(_wp_payload(wp)),
                                   "cost_cny": result.get("cost_cny", 0),
                                   "failure": failure, "status": routing["status"]})

    res_path = layout.stage_dir(board, task_id, stage) / f"{wp_id}.result.json"
    store.write_json(res_path, result)
    entry["status"] = "stale" if routing["stale"] else routing["status"]
    if routing["stale"]:
        st.mark_stale(state, [wp_id])
        st.transition(state, state["stage"], "blocked",
                      next_action="重算受影响工作包", blocked_reason=routing.get("blocked_reason"))
    elif stage == state["stage"]:
        if routing["status"] == "pass":
            st.transition(state, stage, "done", next_action="下一工作包")
        elif routing["status"] == "return_upstream":
            st.transition(state, stage, "blocked", next_action="定向返工",
                          blocked_reason=str(routing.get("design_check", {}).get("gap")
                                             or routing.get("blocked_reason")))
        elif routing["status"] == "verify_gap":
            st.transition(state, stage, "awaiting_confirm", next_action="派查证补证据")
        elif routing.get("awaiting_confirm"):
            st.transition(state, stage, "awaiting_confirm",
                          next_action="集中确认单待用户答复", blocked_reason=routing.get("blocked_reason"))
        else:
            st.transition(state, stage, "blocked", next_action="暂停该分支",
                          blocked_reason=routing.get("blocked_reason"))
    # 晚到结果（stage != 当前阶段）：只记账与检查点，不回退当前阶段
    st.add_checkpoint(state, wp_id, {"status": routing["status"],
                                     "result": rel_to_board(res_path, board)})
    st.save_state(board, task_id, state)
    routing["accepted"] = True
    routing["result_path"] = str(res_path)
    return routing


def _load_decisions(board: Path) -> list:
    ddir = board / layout.DEC
    out = []
    if ddir.exists():
        for p in sorted(ddir.glob("*.json")):
            out.append(store.read_json(p))
    return out


def _load_evidence_ids(board: Path) -> set:
    ids = set()
    for d in (board / layout.RESEARCH, board / layout.REFS):
        if d.exists():
            for p in d.glob("*.json"):
                obj = store.read_json(p)
                if isinstance(obj, dict) and "evidence_id" in obj:
                    ids.add(obj["evidence_id"])
    return ids