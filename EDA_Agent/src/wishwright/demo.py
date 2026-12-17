"""离线演示：Buck 三路分流 + 断点恢复。零付费、不跑 EDA/仿真。

用 tests/fixtures 的样例，在临时板目录上跑：需求锁→方案锁→P4 三份设计结果分流→resume。
"""
import shutil
import tempfile
from pathlib import Path

from .artifacts import store
from .checks import gates
from .paths import AGENT_ROOT
from .runtime import dispatch, init_project, state as st

FIX = AGENT_ROOT / "tests" / "fixtures"


def _seed_baseline(board: Path):
    for d in store.read_json(FIX / "decisions-buck.json"):
        store.write_json(board / "baseline" / "decisions" / f"{d['decision_id']}.json", d)
    for e in store.read_json(FIX / "evidence-buck.json"):
        store.write_json(board / "evidence" / "refs" / f"{e['evidence_id']}.json", e)


def run_demo(verbose: bool = True) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="wf-demo-"))
    try:
        envelope = {"board_cost_cap_cny": 50, "model_cost_cap_cny": 2, "max_layers": 4,
                    "destructive_allowed": False, "non_goals": ["射频", "高速串行"],
                    "external_fetch": "ask", "board_size_max_cm": {"x_cm": 10, "y_cm": 10}}
        board = init_project.init_board("demo-buck", root=tmp, interaction="auto", envelope=envelope)
        task_id = "demo-buck-t1"
        req = store.read_json(FIX / "requirement-buck.json")
        gates.h1(board, req, auto=True)
        scheme = store.read_json(FIX / "scheme-buck.json")
        gates.h2s(board, scheme, auto=True)
        _seed_baseline(board)
        scheme_version = gates.scheme_lock(board)["version"]
        req_refs = [m["id"] for m in req["metrics"]]

        outcomes = {}
        for name in ("complete", "display-only", "missing-evidence"):
            design = store.read_json(FIX / f"design-buck-{name}.json")
            wp = dispatch.make_wp(
                board, task_id, "P4", "hardware-design",
                goal=f"Buck 设计交接样例：{name}", skill="domain/power/buck-digital-loop",
                input_versions={"scheme": scheme_version}, expected_output="design",
                requirement_refs=req_refs)
            assert not wp.get("refused"), wp
            result = {"wp_id": wp["wp_id"], "status": "pass", "stage": "P4",
                      "artifacts": [f"stages/P4/{name}.design.json"], "evidence_refs": [],
                      "unresolved": [], "next_suggestion": "交原理图岗位"}
            routing = dispatch.accept_result(
                board, task_id, wp["wp_id"], result, design=design,
                merge_gate="H4", envelope=envelope, auto=True)
            outcomes[name] = routing["status"]
            if verbose:
                print(f"  {name:18s} → {routing['status']}")

        # 断点恢复：关会话重开从 state.json 续
        r = st.resume(board, task_id)
        if verbose:
            print(f"  resume → stage={r['stage']} status={r['status']} next={r['next_action']}")
        return {"outcomes": outcomes, "resume": r,
                "expected": {"complete": "pass", "display-only": "return_upstream",
                             "missing-evidence": "verify_gap"}}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    out = run_demo()
    ok = out["outcomes"] == out["expected"]
    print("DEMO", "PASS" if ok else "FAIL")
    raise SystemExit(0 if ok else 1)