#!/usr/bin/env python3
"""用离线 fixture 填充演示板 Output/buck-digital-loop（新结构 §9 的可见样例）。

静态施工：不跑 EDA/仿真，器件证据为 fixture 占位（非真实器件）。
可复现：python EDA_Agent/build/populate_demo_board.py
已存在则只报告状态，不覆盖。
"""
import sys
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AGENT_ROOT / "src"))

from wishwright.artifacts import store          # noqa: E402
from wishwright.checks import gates             # noqa: E402
from wishwright.paths import OUTPUT_ROOT        # noqa: E402
from wishwright.runtime import dispatch, init_project, state as st  # noqa: E402

FIX = AGENT_ROOT / "tests" / "fixtures"
SLUG = "buck-digital-loop"
ENV = {"board_cost_cap_cny": 50, "model_cost_cap_cny": 2, "max_layers": 4,
       "destructive_allowed": False, "non_goals": ["射频", "高速串行", "机械结构件", "EMC预认证", "量产DFT"],
       "external_fetch": "ask", "board_size_max_cm": {"x_cm": 10, "y_cm": 10}}


def main():
    board = OUTPUT_ROOT / SLUG
    if (board / "board.json").exists():
        s = st.load_state(board, store.read_json(board / "board.json")["active_task"])
        print(f"演示板已存在: {board}　stage={s['stage']} status={s['status']}")
        return 0
    board = init_project.init_board(SLUG, interaction="auto", envelope=ENV,
                                    name="Buck 数字闭环降压电源（静态 fixture 演示）")
    task = store.read_json(board / "board.json")["active_task"]
    req = store.read_json(FIX / "requirement-buck.json")
    gates.h1(board, req, auto=True)
    gates.h2s(board, store.read_json(FIX / "scheme-buck.json"), auto=True)
    for d in store.read_json(FIX / "decisions-buck.json"):
        store.write_json(board / "baseline" / "decisions" / f"{d['decision_id']}.json", d)
    for e in store.read_json(FIX / "evidence-buck.json"):
        store.write_json(board / "evidence" / "refs" / f"{e['evidence_id']}.json", e)
    sv = gates.scheme_lock(board)["version"]
    wp = dispatch.make_wp(board, task, "P4", "hardware-design", "Buck 完整设计交接（fixture）",
                          "domain/power/buck-digital-loop", {"scheme": sv}, "design",
                          requirement_refs=[m["id"] for m in req["metrics"]])
    result = {"wp_id": wp["wp_id"], "status": "pass", "stage": "P4",
              "artifacts": ["baseline/design/design.json"], "evidence_refs": ["E-U1", "E-L1", "E-COUT", "E-SENSE"],
              "unresolved": [], "next_suggestion": "交原理图岗位（P5 需 H4，已授权；真机施工二期）"}
    out = dispatch.accept_result(board, task, wp["wp_id"], result,
                                 design=store.read_json(FIX / "design-buck-complete.json"),
                                 merge_gate="H4", envelope=ENV, auto=True)
    (board / "README.md").write_text(
        "# Buck 数字闭环演示板（静态 fixture）\n\n"
        "本板由 `EDA_Agent/build/populate_demo_board.py` 用离线 fixture 填充，演示总规划 §9 新目录结构：\n"
        "baseline（真相，过门合并）/ tasks（提案过程）/ evidence（板级证据）/ releases（不可变发布）/ eda（唯一工作工程）。\n\n"
        "**这不是真实工程**：器件证据为 fixture 占位，未跑 EDA/仿真，eda/ 为空，releases/ 为空。\n"
        "已过 H1（需求锁）→ H2S（方案锁）→ P4 设计 pass → H4（设计锁+写入授权）。P5 真机施工留待二期。\n",
        encoding="utf-8")
    print(f"演示板就绪: {board}")
    print(f"  P4 路由: {out['status']}　合并H4: {out['merged']}")
    print(f"  需求锁/方案锁/设计锁/授权: "
          f"{bool(gates.requirement_lock(board))}/{bool(gates.scheme_lock(board))}/"
          f"{bool(gates.design_lock(board))}/{bool(gates.authorization(board))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())