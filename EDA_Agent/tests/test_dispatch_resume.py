import _bootstrap  # noqa: F401
import _helpers as H
import tempfile
import unittest
from pathlib import Path

from wishwright.artifacts import store
from wishwright.checks import gates
from wishwright.demo import FIX, _seed_baseline
from wishwright.runtime import budget, dispatch, init_project, state as st


class TestDispatchResume(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-test-")
        self.root = Path(self.tmp.name)
        self.env = dict(H.ENV)
        self.board = init_project.init_board("bd", root=self.root, interaction="auto", envelope=self.env)
        self.task = "bd-t1"
        gates.h1(self.board, store.read_json(FIX / "requirement-buck.json"), auto=True)
        gates.h2s(self.board, store.read_json(FIX / "scheme-buck.json"), auto=True)
        _seed_baseline(self.board)
        self.sv = gates.scheme_lock(self.board)["version"]

    def tearDown(self):
        self.tmp.cleanup()

    def _wp(self, name="交接"):
        # 目标随样例变化：同输入已失败不重复付费（新纪律），不同目标允许再派
        return dispatch.make_wp(self.board, self.task, "P4", "hardware-design",
                                f"Buck 设计交接 {name}", "domain/power/buck-digital-loop",
                                {"scheme": self.sv}, "design", requirement_refs=list(H.ALL8))

    def test_refused_without_scheme(self):
        b2 = init_project.init_board("bd2", root=self.root)
        gates.h1(b2, store.read_json(FIX / "requirement-buck.json"), auto=True)
        out = dispatch.make_wp(b2, "bd2-t1", "P4", "hardware-design", "g",
                               "domain/power/buck-digital-loop", {}, "design")
        self.assertTrue(out["refused"])

    def test_three_way_and_merge(self):
        for name, expected, merged in [("complete", "pass", True),
                                       ("display-only", "return_upstream", False),
                                       ("missing-evidence", "verify_gap", False)]:
            wp = self._wp(name)
            self.assertFalse(wp.get("refused"))
            design = store.read_json(FIX / f"design-buck-{name}.json")
            result = {"wp_id": wp["wp_id"], "status": "pass", "stage": "P4",
                      "artifacts": [], "evidence_refs": [], "unresolved": [],
                      "next_suggestion": "x"}
            out = dispatch.accept_result(self.board, self.task, wp["wp_id"], result,
                                         design=design, merge_gate="H4",
                                         envelope=self.env, auto=True)
            self.assertEqual(out["status"], expected, name)
            self.assertEqual(out["merged"], merged, name)
        self.assertIsNotNone(gates.design_lock(self.board))
        self.assertIsNotNone(gates.authorization(self.board))

    def test_resume(self):
        wp = self._wp()
        design = store.read_json(FIX / "design-buck-display-only.json")
        result = {"wp_id": wp["wp_id"], "status": "pass", "stage": "P4",
                  "artifacts": [], "evidence_refs": [], "unresolved": [], "next_suggestion": "x"}
        dispatch.accept_result(self.board, self.task, wp["wp_id"], result, design=design)
        r = st.resume(self.board, self.task)
        self.assertEqual(r["status"], "blocked")
        self.assertIsNotNone(r["last_checkpoint"])
        self.assertIn("返工", r["next_action"])

    def test_budget_no_repeat(self):
        payload = {"q": 1}
        budget.record(self.board, self.task, {"input_hash": budget.input_hash(payload),
                                              "failure": "same", "cost_cny": 0.1})
        self.assertFalse(budget.can_retry(self.board, self.task, payload, "same"))
        self.assertTrue(budget.can_retry(self.board, self.task, payload, "different"))
        self.assertAlmostEqual(budget.spent(self.board, self.task), 0.1)


if __name__ == "__main__":
    unittest.main()