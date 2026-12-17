"""派工与接收：前置门拒派、工作包单、结果契约校验、三路分流、过门合并、检查点。

正常派工由本脚本完成；模型只处理例外。产物先提案（tasks/），过门才并入 baseline。
"""
from pathlib import Path

from ..artifacts import store
from ..checks import contract, design_check, gates, id_chain
from ..paths import task_dir, rel_to_board
from . import state as st


def make_wp(board: Path, task_id: str, stage: str, role: str, goal: str,
            skill: str, input_versions: dict, expected_output: str,
            read_slice: list | None = None, budget_cap: dict | None = None,
            skill_version: str = "0.1.0") -> dict:
    ok, reason = gates.check_prereq(board, stage)
    state = st.load_state(board, task_id)
    if not ok:
        st.transition(state, stage, "blocked", next_action="补前置", blocked_reason=reason)
        st.save_state(board, task_id, state)
        return {"refused": True, "reason": reason}
    wp_id = f"{task_id}-{stage}-{len(state['work_packages']) + 1:02d}"
    wp = {"wp_id": wp_id, "task_id": task_id, "stage": stage, "role": role,
          "goal": goal, "input_versions": input_versions, "read_slice": read_slice or [],
          "skill": skill, "skill_version": skill_version,
          "expected_output": expected_output, "budget_cap": budget_cap or {"cost_cap_cny": 0.5}}
    errs = contract.validate(wp, contract.load_schema("work_package"))
    if errs:
        raise ValueError(f"工作包契约不过: {errs}")
    wp_path = task_dir(board, task_id) / "stages" / stage / f"{wp_id}.wp.json"
    store.write_json(wp_path, wp)
    state["work_packages"].append({"wp_id": wp_id, "stage": stage, "role": role,
                                   "path": rel_to_board(wp_path, board), "status": "pending"})
    st.transition(state, stage, "running", next_action=f"执行 {wp_id}")
    st.save_state(board, task_id, state)
    return {"refused": False, "wp_id": wp_id, "path": str(wp_path)}


def accept_result(board: Path, task_id: str, wp_id: str, result: dict,
                  design: dict | None = None, merge_gate: str | None = None,
                  envelope: dict | None = None, auto: bool = False) -> dict:
    errs = contract.validate(result, contract.load_schema("result"))
    if errs:
        return {"accepted": False, "errors": errs}
    state = st.load_state(board, task_id)
    routing = {"status": result["status"], "merged": False, "gate": None}

    if design is not None:
        req_lock = gates.requirement_lock(board) or {}
        req_ids = set(req_lock.get("metric_ids", []))
        decisions = _load_decisions(board)
        dec_ids = {d["decision_id"] for d in decisions}
        ev_ids = _load_evidence_ids(board)
        sem = design_check.check_design(design, req_ids)
        chain_errs = id_chain.check_id_chain(design, req_ids, dec_ids, ev_ids)
        routing["design_check"] = sem
        routing["id_chain_errors"] = chain_errs
        if chain_errs:
            sem = {"status": "return_upstream", "gap": {"field": "id_chain", "reason": chain_errs}}
            routing["design_check"] = sem
        result["status"] = sem["status"]
        routing["status"] = sem["status"]
        if sem["status"] == "pass" and merge_gate == "H4":
            allows, why = gates.envelope_allows(envelope or {}, {"cost_cny": 0, "layers": design.get("architecture", {}).get("budget", {}).get("layers", 2)})
            if auto and not allows:
                routing["status"] = "blocked"
                routing["blocked_reason"] = f"超信封: {why}"
            else:
                gates.h4(board, design, envelope=envelope, auto=auto)
                routing["merged"] = True
                routing["gate"] = "H4"

    # 记录结果与检查点
    res_path = task_dir(board, task_id) / "stages" / result.get("stage", state["stage"]) / f"{wp_id}.result.json"
    store.write_json(res_path, result)
    for wp in state["work_packages"]:
        if wp["wp_id"] == wp_id:
            wp["status"] = routing["status"]
    if routing["status"] == "pass":
        st.transition(state, state["stage"], "done", next_action="下一工作包")
    elif routing["status"] == "return_upstream":
        st.transition(state, state["stage"], "blocked", next_action="定向返工",
                      blocked_reason=str(routing.get("design_check", {}).get("gap")))
    elif routing["status"] == "verify_gap":
        st.transition(state, state["stage"], "awaiting_confirm", next_action="派查证补证据")
    else:
        st.transition(state, state["stage"], "blocked", next_action="暂停该分支",
                      blocked_reason=routing.get("blocked_reason"))
    st.add_checkpoint(state, wp_id, {"status": routing["status"], "result": rel_to_board(res_path, board)})
    st.save_state(board, task_id, state)
    routing["accepted"] = True
    routing["result_path"] = str(res_path)
    return routing


def _load_decisions(board: Path) -> list:
    ddir = board / "baseline" / "decisions"
    out = []
    if ddir.exists():
        for p in sorted(ddir.glob("*.json")):
            out.append(store.read_json(p))
    return out


def _load_evidence_ids(board: Path) -> set:
    ids = set()
    for sub in ("research", "refs"):
        d = board / "evidence" / sub
        if d.exists():
            for p in d.glob("*.json"):
                obj = store.read_json(p)
                if isinstance(obj, dict) and "evidence_id" in obj:
                    ids.add(obj["evidence_id"])
    return ids