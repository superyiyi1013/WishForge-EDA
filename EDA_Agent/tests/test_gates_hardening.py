"""门与信封硬化回归：先证漏洞（红），后验修复（绿）。

反例来源：00-codex §5.2 退出判据 / §7 交互与信封 / §11 门。
"""
import _bootstrap  # noqa: F401
import _helpers as H
import tempfile
import unittest
from pathlib import Path

from wishwright.artifacts import store
from wishwright import layout
from wishwright.checks import gates
from wishwright.runtime import init_project


class TestGatesHardening(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-gate-")
        self.root = Path(self.tmp.name)
        self.board = H.new_board(self.root)
        self.task = "bd-t1"

    def tearDown(self):
        self.tmp.cleanup()

    # ---- H1：需求冻结退出判据必须脚本可查 ----
    def test_h1_rejects_empty_metrics(self):
        req = store.read_json(H.FIX / "requirement-buck.json")
        req["metrics"] = []
        out = gates.h1(self.board, req, auto=True)
        self.assertEqual(out["status"], "rejected")
        self.assertIsNone(gates.requirement_lock(self.board))

    def test_h1_rejects_duplicate_metric_ids(self):
        req = store.read_json(H.FIX / "requirement-buck.json")
        req["metrics"].append(dict(req["metrics"][0]))
        out = gates.h1(self.board, req, auto=True)
        self.assertEqual(out["status"], "rejected")

    def test_h1_rejects_open_contradiction(self):
        req = store.read_json(H.FIX / "requirement-buck.json")
        req["contradictions"] = [{"id": "C1", "text": "成本与层数冲突", "status": "open"}]
        out = gates.h1(self.board, req, auto=True)
        self.assertEqual(out["status"], "rejected")
        self.assertIsNone(gates.requirement_lock(self.board))

    def test_h1_interactive_needs_answers(self):
        b = H.new_board(self.root, slug="bi", auto=False)
        req = store.read_json(H.FIX / "requirement-buck.json")
        out = gates.h1(b, req, auto=False)
        self.assertEqual(out["status"], "awaiting_confirm")
        self.assertIsNone(gates.requirement_lock(b))
        out = gates.h1(b, req, auto=False, answers=[{"question": "指标确认", "answer": "同意推荐值"}])
        self.assertEqual(out["status"], "merged")
        lock = gates.requirement_lock(b)
        self.assertTrue(lock["answers"])

    # ---- H2S：方案退出判据（覆盖/预算闭合）----
    def test_h2s_requires_requirement_lock(self):
        out = gates.h2s(self.board, store.read_json(H.FIX / "scheme-buck.json"), auto=True)
        self.assertEqual(out["status"], "rejected")

    def test_h2s_requires_must_metric_coverage(self):
        gates.h1(self.board, store.read_json(H.FIX / "requirement-buck.json"), auto=True)
        scheme = store.read_json(H.FIX / "scheme-buck.json")
        for m in scheme["architecture"]["modules"]:
            m["requirement_refs"] = [r for r in m.get("requirement_refs", []) if r != "R-PROT"]
        out = gates.h2s(self.board, scheme, auto=True)
        self.assertEqual(out["status"], "rejected")
        self.assertIn("R-PROT", str(out.get("missing", out)))

    def test_h2s_budget_closure(self):
        gates.h1(self.board, store.read_json(H.FIX / "requirement-buck.json"), auto=True)
        scheme = store.read_json(H.FIX / "scheme-buck.json")
        scheme["architecture"]["budget"]["allocations"] = [
            {"module_id": "M-POWER", "cost_cny": 40}]  # 单项已超总预算 35
        out = gates.h2s(self.board, scheme, auto=True)
        self.assertEqual(out["status"], "rejected")

    # ---- H4：唯一写入授权点的前置与信封 ----
    def test_h4_requires_locks(self):
        out = gates.h4(self.board, H.complete_design(), envelope=H.ENV, auto=True)
        self.assertEqual(out["status"], "rejected")
        self.assertIsNone(gates.authorization(self.board))

    def test_h4_auto_board_cost_over_envelope(self):
        H.seed(self.board)
        d = H.complete_design()
        d["architecture"]["budget"]["cost_cny"] = 60  # 超板级成本上限 50
        out = gates.h4(self.board, d, envelope=H.ENV, auto=True)
        self.assertEqual(out["status"], "blocked")
        self.assertIsNone(gates.authorization(self.board))

    def test_h4_interactive_needs_answers(self):
        H.seed(self.board)
        out = gates.h4(self.board, H.complete_design(), auto=False)
        self.assertEqual(out["status"], "awaiting_confirm")
        self.assertIsNone(gates.authorization(self.board))
        out = gates.h4(self.board, H.complete_design(), auto=False,
                       answers=[{"question": "写入范围", "answer": "同意 schematic+pcb"}])
        self.assertEqual(out["status"], "merged")

    # ---- F-13/F-14：设计锁单调版本 + 设计修订传播 stale ----
    def test_h4_revision_bumps_lock_and_marks_stale(self):
        from wishwright.runtime import state as st
        H.seed(self.board)
        task = store.read_json(layout.board_file(self.board))["active_task"]
        state = st.load_state(self.board, task)
        state["work_packages"].append(
            {"wp_id": f"{task}-P5-01", "stage": "P5", "status": "pending",
             "input_versions": {"design": 1, "scheme": 1}})
        st.save_state(self.board, task, state)
        d = H.complete_design()
        out = gates.h4(self.board, d, envelope=H.ENV, auto=True)
        self.assertEqual(out["design_version"], 1)
        d2 = H.complete_design()
        d2["revisions"] = [{"id": "REV-1", "change": "COUT_HF2 改接 VOUT"}]
        out2 = gates.h4(self.board, d2, envelope=H.ENV, auto=True)
        self.assertEqual(out2["design_version"], 2)
        self.assertIn(f"{task}-P5-01", out2["stale_marked"])
        state = st.load_state(self.board, task)
        wp = [w for w in state["work_packages"] if w["wp_id"] == f"{task}-P5-01"][0]
        self.assertEqual(wp["status"], "stale")
        out3 = gates.h4(self.board, d2, envelope=H.ENV, auto=True)
        self.assertEqual(out3["design_version"], 2)  # 同内容重并不递增

    # ---- H2R：任何模式不自动豁免 ----
    def test_h2r_never_auto_exempt(self):
        out = gates.h2r(self.board, {"action": "获取外部参考", "source": "http://example"})
        self.assertEqual(out["status"], "awaiting_confirm")
        out = gates.h2r(self.board, {"action": "获取外部参考", "source": "http://example"},
                        answers=[{"question": "许可确认", "answer": "允许获取该参考"}])
        self.assertEqual(out["status"], "approved")

    # ---- H5：saved-export 诚实 + release 实体 ----
    def _release(self, name="r1"):
        rd = self.board / "releases" / name
        store.write_json(rd / "manifest.json", {"_fixture": True, "files": ["project.eprj3", "gerber.zip"]})
        return rd

    def _report(self, export_state="passed"):
        return {"report_id": "FR-1", "checks": [
            {"item": "netlist_diff", "state": "passed", "evidence_ref": "E-U1"},
            {"item": "drc", "state": "not_executed"}],
            "acceptance_scope": "设计意图层（fixture 演示）",
            "deferred_scope": ["真机 DRC"],
            "saved_export": {"state": export_state, "hash": "fixture-hash"}}

    def test_h5_requires_release_dir(self):
        H.seed(self.board)
        out = gates.h5(self.board, self.board / "releases" / "ghost", self._report(), auto=True)
        self.assertEqual(out["status"], "rejected")

    def test_h5_refuses_unsaved_export(self):
        H.seed(self.board)
        out = gates.h5(self.board, self._release(), self._report("not_executed"), auto=True)
        self.assertEqual(out["status"], "rejected")
        self.assertEqual(store.read_json(layout.board_file(self.board))["baseline_version"], 0)

    def test_h5_merges_with_honest_release(self):
        H.seed(self.board)
        out = gates.h5(self.board, self._release(), self._report(), auto=True)
        self.assertEqual(out["status"], "merged")
        self.assertEqual(store.read_json(layout.board_file(self.board))["baseline_version"], 1)
        self.assertTrue((self.board / layout.BASELINE / "release-pointer.json").exists())

    # ---- P0：全自动信封字段齐全，否则拒建 ----
    def test_init_auto_requires_complete_envelope(self):
        with self.assertRaises(ValueError):
            init_project.init_board("bx", root=self.root, interaction="auto", envelope={})
        with self.assertRaises(ValueError):
            init_project.init_board("bx", root=self.root, interaction="auto",
                                    envelope={"board_cost_cap_cny": 50})
        b = init_project.init_board("bok", root=self.root, interaction="interactive")
        self.assertTrue((b / layout.BOARD_FILE).exists())

    # ---- 信封：板级成本/尺寸/外部获取 ----
    def test_envelope_external_fetch_never_auto(self):
        ok, why = gates.envelope_allows(H.ENV, {"external_fetch": True})
        self.assertFalse(ok)

    def test_envelope_board_size(self):
        ok, _ = gates.envelope_allows(H.ENV, {"size_x_cm": 12, "size_y_cm": 12})
        self.assertFalse(ok)
        ok, _ = gates.envelope_allows(H.ENV, {"size_x_cm": 6, "size_y_cm": 6})
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()