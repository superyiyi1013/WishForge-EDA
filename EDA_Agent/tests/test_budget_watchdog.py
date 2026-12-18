"""预算强制与看门狗三态回归：计量不是摆设，偏航/停摆/空转脚本可查。

反例来源：00-codex §10.2（三态）/ §10.4（同输入同失败不重复付费、额度不足停付费）。
"""
import _bootstrap  # noqa: F401
import _helpers as H
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from wishwright.artifacts import store
from wishwright import layout
from wishwright.checks import gates
from wishwright.runtime import budget, dispatch, state as st, watchdog


class TestBudgetEnforce(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-budget-")
        self.root = Path(self.tmp.name)
        self.board = H.new_board(self.root)
        self.task = "bd-t1"
        H.seed(self.board)

    def tearDown(self):
        self.tmp.cleanup()

    def test_budget_cap_refuses_dispatch(self):
        budget.record(self.board, self.task, {"cost_cny": 2.5, "input_hash": "x", "failure": None})
        out = H.make_p4_wp(self.board, self.task)
        self.assertTrue(out["refused"])
        self.assertIn("预算", out["reason"])

    def test_same_input_failure_refuses_redispatch(self):
        wp = H.make_p4_wp(self.board, self.task)
        d = store.read_json(H.FIX / "design-buck-display-only.json")
        dispatch.accept_result(self.board, self.task, wp["wp_id"], H.result(wp["wp_id"]),
                               design=d, merge_gate="H4", envelope=H.ENV, auto=True)
        out = H.make_p4_wp(self.board, self.task)  # 同目标同技能同输入：不得重复付费
        self.assertTrue(out["refused"])
        out = H.make_p4_wp(self.board, self.task, goal="补采样链证据后重设计")
        self.assertFalse(out["refused"])  # 换方法/补证据后允许

    def test_accept_records_journal(self):
        wp = H.make_p4_wp(self.board, self.task)
        dispatch.accept_result(self.board, self.task, wp["wp_id"],
                               H.result(wp["wp_id"], cost_cny=0.2),
                               design=H.complete_design(), merge_gate="H4",
                               envelope=H.ENV, auto=True)
        self.assertAlmostEqual(budget.spent(self.board, self.task), 0.2)


class TestWatchdog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-wd-")
        self.root = Path(self.tmp.name)
        self.board = H.new_board(self.root)
        self.task = "bd-t1"
        H.seed(self.board)

    def tearDown(self):
        self.tmp.cleanup()

    def test_stalled(self):
        s = st.load_state(self.board, self.task)
        old = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(timespec="seconds")
        s["heartbeat"] = old
        store.write_json(layout.state_file(self.board, self.task), s)
        out = watchdog.assess(self.board, self.task, timeout_s=900)
        self.assertTrue(out["stalled"])

    def test_spinning(self):
        payload = {"goal": "g", "skill": "s"}
        for _ in range(2):
            budget.record(self.board, self.task,
                          {"input_hash": budget.input_hash(payload), "failure": "same", "cost_cny": 0.1})
        out = watchdog.assess(self.board, self.task)
        self.assertTrue(out["spinning"])

    def test_drifting(self):
        s = st.load_state(self.board, self.task)
        s["work_packages"].append({"wp_id": "x", "stage": "P4", "role": "hardware-design",
                                   "path": "p", "status": "running",
                                   "requirement_refs": ["R-GHOST"], "input_versions": {}})
        st.save_state(self.board, self.task, s)
        out = watchdog.assess(self.board, self.task)
        self.assertTrue(out["drifting"])


if __name__ == "__main__":
    unittest.main()