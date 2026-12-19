"""ID 链影响分析回归：P8 改版的最小变更范围必须由脚本沿链算出，不靠模型通读整板。

反例来源：00-codex §4.1（影响分析）/ §5.2 P8 / §8.3（ID 链影响分析器）。
"""
import _bootstrap  # noqa: F401
import _helpers as H
import tempfile
import unittest
from pathlib import Path

from wishwright.artifacts import store
from wishwright.checks import contract, impact


class TestImpact(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-impact-")
        self.root = Path(self.tmp.name)
        self.board = H.new_board(self.root)
        H.seed(self.board)
        # 影响分析需要已合并的设计真相
        from wishwright.checks import gates
        gates.h4(self.board, H.complete_design(), envelope=H.ENV, auto=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_requirement_change_impact(self):
        out = impact.analyze(self.board, ["R-IOUT"])
        self.assertEqual(out["errors"], [])
        aff = out["affected"]
        self.assertIn("D-TOPOLOGY", aff["decisions"])
        self.assertIn("M-POWER", aff["modules"])
        self.assertIn("L1", aff["devices"])
        self.assertIn("COUT", aff["devices"])
        self.assertIn("VOUT", aff["nets"])
        self.assertIn("P4", out["stages"])
        self.assertIn("P5", out["stages"])
        self.assertNotIn("D-SAMPLING", aff["decisions"])  # 未涉及决策不得扩大返工

    def test_decision_change_impact(self):
        out = impact.analyze(self.board, ["D-SAMPLING"])
        aff = out["affected"]
        self.assertIn("SENSE_VOUT", aff["nets"])
        self.assertIn("U2", aff["devices"])
        self.assertIn("M-SENSE", aff["modules"])

    def test_unknown_id_errors(self):
        out = impact.analyze(self.board, ["R-GHOST"])
        self.assertTrue(out["errors"])

    def test_impact_schema_valid(self):
        out = impact.analyze(self.board, ["R-IOUT"])
        payload = {k: out[k] for k in ("changed_ids", "affected", "stages", "recheck", "earliest_stage")}
        self.assertEqual(contract.validate(payload, contract.load_schema("impact")), [])

    # ---- ITER-02：吸收历史研究「变更按影响重审」矩阵 ----
    def test_requirement_change_recheck_policy(self):
        out = impact.analyze(self.board, ["R-IOUT"])
        scopes = {r["scope"]: r for r in out["recheck"]}
        self.assertIn("requirements", scopes)
        self.assertEqual(scopes["requirements"]["return_to"], "P1")
        self.assertEqual(scopes["requirements"]["gate"], "H1")
        self.assertEqual(out["earliest_stage"], "P1")
        # 受影响域全部在矩阵里，且每个都带回退节点与门
        self.assertTrue(scopes)
        self.assertTrue(all(r["gate"] and r["note"] for r in out["recheck"]))

    def test_decision_change_recheck_starts_at_p2(self):
        out = impact.analyze(self.board, ["D-SAMPLING"])
        scopes = {r["scope"] for r in out["recheck"]}
        self.assertNotIn("requirements", scopes)  # 未动需求基线不得把返工扩到 H1
        self.assertIn("decisions", scopes)
        self.assertEqual(out["earliest_stage"], "P2")

    def test_unknown_id_has_no_recheck(self):
        out = impact.analyze(self.board, ["R-GHOST"])
        self.assertEqual(out["recheck"], [])
        self.assertIsNone(out["earliest_stage"])


if __name__ == "__main__":
    unittest.main()