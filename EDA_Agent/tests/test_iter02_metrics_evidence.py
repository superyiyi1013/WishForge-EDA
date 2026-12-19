"""ITER-02 吸收历史研究（F-27 指标—证据可机验映射）回归。

历史来源（六份 eda-agent 研究文档，2026-12-01..12-18）：
- 施工计划 §3.2「方案证据」：must 指标在冻结前写结构化 checks（id/stage/method/condition/criterion）
- 五阶段流程与验收规格「证据和按影响重审」：每条检查绑需求、被检版本、工况、方法、结果、证据、局限；
  结果分出通过/未通过/缺证据/待实测/不适用；不适用须有依据，待实测须记录方法与阶段
- 研究成果总结「A/B 双评分」：报「通过数 / 适用项数」，关键项失败直接阻断，缺证据不得标通过

用例：
- TC-14 H1 冻结必须带结构化 checks（缺/重复/空判据 → 拒绝；正例写 check_ids 入锁）
- TC-15 证据报告机验（通过须有真实证据、不适用须依据、待实测须理由+计划、漏项/未知/重复/哈希过期/失败阻断）
- TC-16 P5 出口强制 metrics-report.json 证据（缺失/造假 → return_upstream）
- TC-17 wf.py metrics-check 子命令（合规写出、不合规非零退出不写文件）
"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "EDA_Agent" / "src"))

from wishwright import layout                                      # noqa: E402
from wishwright.artifacts import store                            # noqa: E402
from wishwright.checks import gates                               # noqa: E402
from wishwright.runtime import dispatch, init_project             # noqa: E402

FIX = Path(__file__).parent / "fixtures"
ENV = {"board_cost_cap_cny": 50, "model_cost_cap_cny": 2, "max_layers": 4,
       "destructive_allowed": False, "non_goals": ["射频"], "external_fetch": "ask",
       "board_size_max_cm": {"x_cm": 10, "y_cm": 10}}


def _new_board(root: Path) -> Path:
    return init_project.init_board("bd", root=root, interaction="auto", envelope=dict(ENV))


def _seed(board: Path):
    gates.h1(board, store.read_json(FIX / "requirement-buck.json"), auto=True)
    gates.h2s(board, store.read_json(FIX / "scheme-buck.json"), auto=True)
    for d in store.read_json(FIX / "decisions-buck.json"):
        store.write_json(board / layout.DEC / f"{d['decision_id']}.json", d)
    for e in store.read_json(FIX / "evidence-buck.json"):
        store.write_json(board / layout.REFS / f"{e['evidence_id']}.json", e)


def _report(board: Path, status="passed", evidence=("E-U1",), **overrides) -> dict:
    req = store.read_json(board / layout.REQ / "requirement.json")
    lock = gates.requirement_lock(board)
    items = []
    for m in req["metrics"]:
        for c in m.get("checks", []):
            it = {"check_id": c["id"], "requirement_id": m["id"], "status": status,
                  "result": "fixture", "evidence": list(evidence)}
            it.update(overrides)
            items.append(it)
    return {"report_id": "MER-FIX-1", "requirement_id": req["requirement_id"],
            "requirement_hash": lock["hash"], "checks": items}


class TC14RequirementChecks(unittest.TestCase):
    """H1 冻结前 must 指标必须带结构化验证项。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-m14-")
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_must_without_checks_rejected(self):
        b = _new_board(self.root)
        req = store.read_json(FIX / "requirement-buck.json")
        req["metrics"][0].pop("checks", None)
        out = gates.h1(b, req, auto=True)
        self.assertEqual(out["status"], "rejected", out)
        self.assertIn("checks", str(out.get("errors")))
        self.assertIsNone(gates.requirement_lock(b))

    def test_empty_checks_list_rejected(self):
        b = _new_board(self.root)
        req = store.read_json(FIX / "requirement-buck.json")
        req["metrics"][0]["checks"] = []
        out = gates.h1(b, req, auto=True)
        self.assertEqual(out["status"], "rejected", out)

    def test_duplicate_check_id_rejected(self):
        b = _new_board(self.root)
        req = store.read_json(FIX / "requirement-buck.json")
        dup = dict(req["metrics"][0]["checks"][0])
        req["metrics"][1]["checks"] = [dup]
        out = gates.h1(b, req, auto=True)
        self.assertEqual(out["status"], "rejected", out)
        self.assertIn("重复", str(out.get("errors")))

    def test_blank_criterion_rejected(self):
        b = _new_board(self.root)
        req = store.read_json(FIX / "requirement-buck.json")
        req["metrics"][0]["checks"][0]["criterion"] = "  "
        out = gates.h1(b, req, auto=True)
        self.assertEqual(out["status"], "rejected", out)

    def test_bad_stage_or_method_rejected_by_schema(self):
        b = _new_board(self.root)
        req = store.read_json(FIX / "requirement-buck.json")
        req["metrics"][0]["checks"][0]["stage"] = "P9"
        out = gates.h1(b, req, auto=True)
        self.assertEqual(out["status"], "rejected", out)
        req = store.read_json(FIX / "requirement-buck.json")
        req["metrics"][0]["checks"][0]["method"] = "intuition"
        out = gates.h1(b, req, auto=True)
        self.assertEqual(out["status"], "rejected", out)

    def test_prefer_metric_without_checks_allowed(self):
        b = _new_board(self.root)
        req = store.read_json(FIX / "requirement-buck.json")
        pref = {"id": "R-NICE", "text": "nice to have", "kind": "prefer",
                "source": "fixture", "assumption": True}
        req["metrics"].append(pref)
        out = gates.h1(b, req, auto=True)
        self.assertEqual(out["status"], "merged", out)

    def test_h1_freezes_check_ids_in_lock(self):
        b = _new_board(self.root)
        req = store.read_json(FIX / "requirement-buck.json")
        out = gates.h1(b, req, auto=True)
        self.assertEqual(out["status"], "merged", out)
        self.assertTrue(out.get("check_ids"))
        self.assertEqual(len(out["check_ids"]), len(set(out["check_ids"])))


class TC15MetricsEvidence(unittest.TestCase):
    """证据报告机验：通过要有真证据，不适用要有依据，待实测要有理由和计划。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-m15-")
        self.root = Path(self.tmp.name)
        self.board = _new_board(self.root)
        _seed(self.board)
        from wishwright.checks import metrics_evidence
        self.me = metrics_evidence

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_report_pass(self):
        out = self.me.evaluate(self.board, _report(self.board))
        self.assertTrue(out["ok"], out)
        s = out["summary"]
        self.assertEqual(s["passed"], s["total"])
        self.assertEqual(s["applicable"], s["total"])
        self.assertEqual(s["passed_ratio"], f"{s['total']}/{s['total']}")

    def test_passed_without_evidence_rejected(self):
        r = _report(self.board)
        r["checks"][0]["evidence"] = []
        out = self.me.evaluate(self.board, r)
        self.assertFalse(out["ok"])
        self.assertTrue(any(r["checks"][0]["check_id"] in e for e in out["errors"]), out["errors"])

    def test_passed_with_missing_file_rejected(self):
        r = _report(self.board, evidence=("no/such/evidence.json",))
        out = self.me.evaluate(self.board, r)
        self.assertFalse(out["ok"])

    def test_evidence_path_escape_rejected(self):
        outside = self.root / "outside.txt"
        outside.write_text("secret", encoding="utf-8")
        r = _report(self.board, evidence=("../outside.txt",))
        out = self.me.evaluate(self.board, r)
        self.assertFalse(out["ok"])

    def test_real_board_file_accepted(self):
        ev = self.board / "02-evidence" / "note.txt"
        ev.parent.mkdir(parents=True, exist_ok=True)
        ev.write_text("evidence payload", encoding="utf-8")
        r = _report(self.board, evidence=("02-evidence/note.txt",))
        self.assertTrue(self.me.evaluate(self.board, r)["ok"])

    def test_missing_check_rejected(self):
        r = _report(self.board)
        dropped = r["checks"].pop()
        out = self.me.evaluate(self.board, r)
        self.assertFalse(out["ok"])
        self.assertTrue(any(dropped["check_id"] in e for e in out["errors"]))

    def test_unknown_check_rejected(self):
        r = _report(self.board)
        r["checks"].append({"check_id": "CK-GHOST", "requirement_id": "R-VIN",
                            "status": "passed", "evidence": ["E-U1"]})
        out = self.me.evaluate(self.board, r)
        self.assertFalse(out["ok"])

    def test_duplicate_check_rejected(self):
        r = _report(self.board)
        r["checks"].append(dict(r["checks"][0]))
        out = self.me.evaluate(self.board, r)
        self.assertFalse(out["ok"])

    def test_requirement_hash_mismatch_rejected(self):
        r = _report(self.board)
        r["requirement_hash"] = "deadbeef"
        out = self.me.evaluate(self.board, r)
        self.assertFalse(out["ok"])

    def test_stale_requirement_file_rejected(self):
        r = _report(self.board)
        p = self.board / layout.REQ / "requirement.json"
        obj = store.read_json(p)
        obj["metrics"][0]["text"] += "（改）"
        store.write_json(p, obj)  # 基线改后未重过 H1 → 旧报告失效
        out = self.me.evaluate(self.board, r)
        self.assertFalse(out["ok"])

    def test_not_applicable_requires_basis(self):
        r = _report(self.board)
        r["checks"][0].update(status="not_applicable", basis="")
        self.assertFalse(self.me.evaluate(self.board, r)["ok"])
        r["checks"][0]["basis"] = "该指标为偏好项，本工况不适用"
        out = self.me.evaluate(self.board, r)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["summary"]["applicable"], out["summary"]["total"] - 1)

    def test_not_executed_requires_reason_and_plan(self):
        r = _report(self.board)
        r["checks"][0].update(status="not_executed", unverified_reason="固件未实现", plan="")
        self.assertFalse(self.me.evaluate(self.board, r)["ok"])
        r["checks"][0]["plan"] = "打样后实测按键步进"
        out = self.me.evaluate(self.board, r)
        self.assertTrue(out["ok"], out)
        self.assertLess(out["summary"]["passed"], out["summary"]["applicable"])

    def test_failed_must_blocks(self):
        r = _report(self.board)
        r["checks"][0].update(status="failed", result="纹波 61mVpp 超 50mVpp")
        out = self.me.evaluate(self.board, r)
        self.assertFalse(out["ok"])
        self.assertIn(r["checks"][0]["check_id"], out["blocking_failed"])


class TC16P5RequiresMetricsReport(unittest.TestCase):
    """P5 出口：没有指标证据报告不得结案（与 F-21 的 netdiff 证据同权）。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-m16-")
        self.root = Path(self.tmp.name)
        self.board = _new_board(self.root)
        self.task = "bd-t1"
        _seed(self.board)
        gates.h4(self.board, store.read_json(FIX / "design-buck-complete.json"),
                 envelope=dict(ENV), auto=True)
        store.write_json(self.board / layout.TASKS / self.task / layout.BUILD / "netdiff.json",
                         {"match": True, "pins": 1, "miss": [], "wrong": [], "extra": []})
        self.plan = store.read_json(FIX / "build-plan-buck.json")

    def tearDown(self):
        self.tmp.cleanup()

    def _write_report(self, obj):
        store.write_json(self.board / layout.TASKS / self.task / layout.BUILD / "metrics-report.json", obj)

    def test_missing_metrics_report_returns_upstream(self):
        out = dispatch._check_build_plan(self.board, self.plan)
        self.assertEqual(out["status"], "return_upstream", out)
        self.assertEqual(out["gap"]["field"], "metrics_evidence")

    def test_valid_metrics_report_passes(self):
        self._write_report(_report(self.board))
        out = dispatch._check_build_plan(self.board, self.plan)
        self.assertEqual(out["status"], "pass", out)

    def test_fake_passed_report_returns_upstream(self):
        r = _report(self.board)
        r["checks"][0]["evidence"] = []
        self._write_report(r)
        out = dispatch._check_build_plan(self.board, self.plan)
        self.assertEqual(out["status"], "return_upstream", out)
        self.assertEqual(out["gap"]["field"], "metrics_evidence")


class TC17MetricsCheckCli(unittest.TestCase):
    """wf.py metrics-check：合规写出报告文件，不合规非零退出且不落盘。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-m17-")
        self.root = Path(self.tmp.name)
        self.board = _new_board(self.root)
        _seed(self.board)
        self.rp = self.root / "report.json"
        store.write_json(self.rp, _report(self.board))

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, out_path: Path) -> int:
        from wishwright.__main__ import main
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["metrics-check", "--slug", "bd", "--root", str(self.root),
                       "--report", str(self.rp), "--out", str(out_path)])
        return rc

    def test_cli_writes_on_ok(self):
        out_path = self.root / "out" / "metrics-report.json"
        self.assertEqual(self._run(out_path), 0)
        self.assertTrue(out_path.exists())

    def test_cli_refuses_bad_report(self):
        r = store.read_json(self.rp)
        r["checks"][0]["evidence"] = []
        store.write_json(self.rp, r)
        out_path = self.root / "out" / "metrics-report.json"
        self.assertEqual(self._run(out_path), 1)
        self.assertFalse(out_path.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)