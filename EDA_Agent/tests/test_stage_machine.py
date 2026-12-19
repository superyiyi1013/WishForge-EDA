"""阶段机回归：前置/版本匹配/回环待重算/晚到与重复接收/P3 验证路径/P5–P8 前置。

反例来源：00-codex §5.2–5.3（前置门、仿真回环、定向返工）/ §10.1（状态真源）。
"""
import _bootstrap  # noqa: F401
import _helpers as H
import tempfile
import unittest
from pathlib import Path

from wishwright.artifacts import store
from wishwright.checks import gates
from wishwright.runtime import dispatch, state as st
from wishwright import layout


class TestStageMachine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-stage-")
        self.root = Path(self.tmp.name)
        self.board = H.new_board(self.root)
        self.task = "bd-t1"
        H.seed(self.board)

    def tearDown(self):
        self.tmp.cleanup()

    def _merge_h4(self):
        wp = H.make_p4_wp(self.board, self.task)
        out = dispatch.accept_result(
            self.board, self.task, wp["wp_id"], H.result(wp["wp_id"]),
            design=H.complete_design(), merge_gate="H4", envelope=H.ENV, auto=True)
        self.assertEqual(out["status"], "pass", out)
        return wp

    # ---- 派工入口硬化 ----
    def test_unknown_stage_refused(self):
        out = H.make_p4_wp(self.board, self.task, stage="P9")
        self.assertTrue(out["refused"])

    def test_unknown_role_refused(self):
        out = H.make_p4_wp(self.board, self.task, role="hacker")
        self.assertTrue(out["refused"])

    def test_unknown_skill_refused(self):
        out = H.make_p4_wp(self.board, self.task, skill="domain/power/nope")
        self.assertTrue(out["refused"])

    def test_unknown_expected_output_refused(self):
        out = H.make_p4_wp(self.board, self.task, expected_output="nope_schema")
        self.assertTrue(out["refused"])

    def test_p4_requires_requirement_refs(self):
        out = H.make_p4_wp(self.board, self.task, requirement_refs=None)
        self.assertTrue(out["refused"])
        out = H.make_p4_wp(self.board, self.task, requirement_refs=["R-GHOST"])
        self.assertTrue(out["refused"])

    def test_scheme_version_mismatch_refused(self):
        out = H.make_p4_wp(self.board, self.task, input_versions={"scheme": 99})
        self.assertTrue(out["refused"])
        self.assertIn("版本", out["reason"])

    def test_skill_version_from_frontmatter(self):
        wp = H.make_p4_wp(self.board, self.task)
        obj = store.read_json(Path(wp["path"]))
        from wishwright.paths import AGENT_ROOT
        text = (AGENT_ROOT / "03_skills" / "domain" / "power" / "buck-digital-loop" / "SKILL.md").read_text(encoding="utf-8")
        ver = [l.split(":", 1)[1].strip() for l in text.splitlines() if l.startswith("version:")][0]
        self.assertEqual(obj["skill_version"], ver)

    # ---- 接收硬化 ----
    def test_ghost_wp_accept_refused(self):
        out = dispatch.accept_result(self.board, self.task, "ghost-wp", H.result("ghost-wp"))
        self.assertFalse(out["accepted"])

    def test_double_accept_refused(self):
        wp = self._merge_h4()
        out = dispatch.accept_result(self.board, self.task, wp["wp_id"], H.result(wp["wp_id"]))
        self.assertFalse(out["accepted"])

    def test_result_wp_id_mismatch_refused(self):
        wp = H.make_p4_wp(self.board, self.task)
        out = dispatch.accept_result(self.board, self.task, wp["wp_id"], H.result("other-wp"))
        self.assertFalse(out["accepted"])

    def test_result_stage_path_injection_ignored(self):
        wp = H.make_p4_wp(self.board, self.task)
        out = dispatch.accept_result(
            self.board, self.task, wp["wp_id"],
            H.result(wp["wp_id"], stage="../../evil"),
            design=H.complete_design(), merge_gate="H4", envelope=H.ENV, auto=True)
        self.assertTrue(out["accepted"])
        self.assertIn("01-stages/04-P4", out["result_path"].replace("\\", "/"))
        self.assertFalse(any(self.board.rglob("evil*")))

    def test_late_accept_no_stage_regression(self):
        wp4 = H.make_p4_wp(self.board, self.task)
        self._merge_h4()  # 另派一份并合并，取得 H4
        wp5 = dispatch.make_wp(self.board, self.task, "P5", "schematic", "批次计划",
                               "common/handoff", {"design": 1}, "build_plan",
                               requirement_refs=list(H.ALL8))
        self.assertFalse(wp5.get("refused"), wp5)
        dispatch.accept_result(self.board, self.task, wp5["wp_id"],
                               H.result(wp5["wp_id"], stage="P5"),
                               design=store.read_json(H.FIX / "build-plan-buck.json"))
        # 晚到的 P4 结果不得把当前阶段拉回 P4
        dispatch.accept_result(self.board, self.task, wp4["wp_id"], H.result(wp4["wp_id"]),
                               design=H.complete_design())
        self.assertEqual(st.load_state(self.board, self.task)["stage"], "P5")

    # ---- P3↔P2 回环与待重算 ----
    def test_loopback_marks_stale(self):
        wp = H.make_p4_wp(self.board, self.task)
        lock = gates.h2s(self.board, store.read_json(H.FIX / "scheme-buck.json"), auto=True)
        self.assertEqual(lock["version"], 2)
        self.assertIn(wp["wp_id"], lock.get("stale_marked", []))
        self.assertIn(wp["wp_id"], st.load_state(self.board, self.task)["stale"])
        out = dispatch.accept_result(
            self.board, self.task, wp["wp_id"], H.result(wp["wp_id"]),
            design=H.complete_design(), merge_gate="H4", envelope=H.ENV, auto=True)
        self.assertFalse(out["merged"])
        self.assertTrue(out.get("stale"))

    def test_relock_breaks_p5_prereq(self):
        self._merge_h4()
        req = store.read_json(H.FIX / "requirement-buck.json")
        req["version"] = 2
        req["metrics"][0]["text"] = "输入电压 10–14V（改）"
        gates.h1(self.board, req, auto=True)
        ok, reason = gates.check_prereq(self.board, "P5")
        self.assertFalse(ok)
        self.assertIn("不一致", reason)

    # ---- P3 验证路径 ----
    def _p3(self, fixture):
        wp = dispatch.make_wp(self.board, self.task, "P3", "simulation", "早期验证",
                              "domain/power/buck-digital-loop",
                              {"scheme": gates.scheme_lock(self.board)["version"]},
                              "verification", requirement_refs=["R-LOOP"])
        self.assertFalse(wp.get("refused"), wp)
        return dispatch.accept_result(self.board, self.task, wp["wp_id"],
                                      H.result(wp["wp_id"], stage="P3"),
                                      design=store.read_json(H.FIX / fixture))

    def test_verification_calc_pass(self):
        out = self._p3("verification-buck-calc-pass.json")
        self.assertEqual(out["status"], "pass")

    def test_verification_failed_blocks_loopback(self):
        out = self._p3("verification-buck-failed.json")
        self.assertEqual(out["status"], "blocked")
        self.assertIn("P2", str(out.get("blocked_reason", "")) + str(out.get("loopback", "")))

    def test_verification_revision_routes_p2(self):
        out = self._p3("verification-buck-revision.json")
        self.assertEqual(out["status"], "return_upstream")
        self.assertIn("P2", str(out.get("design_check", {}).get("gap", {})))

    def test_verification_sim_requires_signoff(self):
        out = self._p3("verification-buck-sim-nosignoff.json")
        self.assertEqual(out["status"], "blocked")
        self.assertIn("签认", str(out.get("blocked_reason", "")))

    # ---- P5–P8 前置 ----
    def _netdiff_ok(self):
        """F-21：P5 结案必须有读回零差证据；ITER-02：同时给指标证据报告。"""
        build = self.board / layout.TASKS / self.task / layout.BUILD
        store.write_json(build / "netdiff.json",
                         {"match": True, "pins": 1, "miss": [], "wrong": [], "extra": []})
        store.write_json(build / "metrics-report.json", H.metrics_report(self.board))

    def test_p6_requires_p5_pass(self):
        self._merge_h4()
        ok, _ = gates.check_prereq(self.board, "P6", st.load_state(self.board, self.task))
        self.assertFalse(ok)
        wp5 = dispatch.make_wp(self.board, self.task, "P5", "schematic", "批次计划",
                               "common/handoff", {"design": 1}, "build_plan",
                               requirement_refs=list(H.ALL8))
        self._netdiff_ok()
        dispatch.accept_result(self.board, self.task, wp5["wp_id"],
                               H.result(wp5["wp_id"], stage="P5"),
                               design=store.read_json(H.FIX / "build-plan-buck.json"))
        ok, _ = gates.check_prereq(self.board, "P6", st.load_state(self.board, self.task))
        self.assertTrue(ok)

    def test_p7_requires_p6_pass(self):
        self._merge_h4()
        ok, _ = gates.check_prereq(self.board, "P7", st.load_state(self.board, self.task))
        self.assertFalse(ok)

    def test_p8_requires_release(self):
        ok, _ = gates.check_prereq(self.board, "P8")
        self.assertFalse(ok)
        rd = self.board / "releases" / "r1"
        store.write_json(rd / "manifest.json", {"_fixture": True, "files": ["project.eprj3"]})
        report = {"report_id": "FR-1", "checks": [{"item": "netlist_diff", "state": "passed"}],
                  "acceptance_scope": "fixture", "deferred_scope": [],
                  "saved_export": {"state": "passed", "hash": "fixture"}}
        gates.h5(self.board, rd, report, auto=True)
        ok, _ = gates.check_prereq(self.board, "P8")
        self.assertTrue(ok)

    # ---- P5 批次计划契约 ----
    def test_build_plan_version_mismatch(self):
        self._merge_h4()
        wp5 = dispatch.make_wp(self.board, self.task, "P5", "schematic", "批次计划",
                               "common/handoff", {"design": 1}, "build_plan",
                               requirement_refs=list(H.ALL8))
        plan = store.read_json(H.FIX / "build-plan-buck.json")
        plan["design_version"] = 99
        out = dispatch.accept_result(self.board, self.task, wp5["wp_id"],
                                     H.result(wp5["wp_id"], stage="P5"), design=plan)
        self.assertEqual(out["status"], "return_upstream")

    def test_build_plan_valid_proposal_pass(self):
        self._merge_h4()
        wp5 = dispatch.make_wp(self.board, self.task, "P5", "schematic", "批次计划",
                               "common/handoff", {"design": 1}, "build_plan",
                               requirement_refs=list(H.ALL8))
        self._netdiff_ok()
        out = dispatch.accept_result(self.board, self.task, wp5["wp_id"],
                                     H.result(wp5["wp_id"], stage="P5"),
                                     design=store.read_json(H.FIX / "build-plan-buck.json"))
        self.assertEqual(out["status"], "pass")


if __name__ == "__main__":
    unittest.main()