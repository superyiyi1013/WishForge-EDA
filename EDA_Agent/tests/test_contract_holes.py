"""契约与语义漏洞回归：设计产物必须先过契约再语义；结构畸形不得崩溃或混过门。

反例来源：00-codex §6.4（提案先校验）/ §5.2 P4 退出 / §10.2 偏航防护。
"""
import _bootstrap  # noqa: F401
import _helpers as H
import tempfile
import unittest
from pathlib import Path

from wishwright.artifacts import store
from wishwright import layout
from wishwright.checks import contract, gates
from wishwright.runtime import dispatch


class TestContractHoles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-hole-")
        self.root = Path(self.tmp.name)
        self.board = H.new_board(self.root)
        self.task = "bd-t1"
        H.seed(self.board)

    def tearDown(self):
        self.tmp.cleanup()

    def _accept(self, design, **kw):
        wp = H.make_p4_wp(self.board, self.task)
        self.assertFalse(wp.get("refused"), wp)
        return dispatch.accept_result(
            self.board, self.task, wp["wp_id"], H.result(wp["wp_id"]),
            design=design, merge_gate="H4", envelope=H.ENV, auto=True, **kw)

    def test_accept_validates_design_contract(self):
        d = H.complete_design()
        del d["design_id"]  # 缺必填字段：旧版不校验设计契约，直接混过 H4
        out = self._accept(d)
        self.assertEqual(out["status"], "return_upstream")
        self.assertFalse(out["merged"])
        self.assertIsNone(gates.authorization(self.board))

    def test_devices_string_items_no_crash(self):
        d = H.complete_design()
        d["devices"] = ["U1"]  # 旧版：语义检查 .get 直接 AttributeError
        out = self._accept(d)
        self.assertEqual(out["status"], "return_upstream")
        self.assertFalse(out["merged"])

    def test_empty_requirement_refs_rejected(self):
        d = H.complete_design()
        d["requirement_refs"] = []  # 偏航：不服务任何需求也能 pass
        out = self._accept(d)
        self.assertEqual(out["status"], "return_upstream")
        self.assertFalse(out["merged"])

    def test_protection_hole_returns_upstream(self):
        d = store.read_json(H.FIX / "design-buck-protection-hole.json")
        out = self._accept(d)
        self.assertEqual(out["status"], "return_upstream")
        self.assertIn("protection", str(out.get("design_check", {}).get("gap", {})))

    def test_actuate_only_chain_rejected(self):
        d = H.complete_design()
        d["control_chain"]["links"] = [
            {"step": "actuate", "from": "PWM", "to": "GATE", "net": "GATE_DRV",
             "device_ref": "U1", "actuator": True}]  # 五问只剩一问，旧版判 pass
        out = self._accept(d)
        self.assertEqual(out["status"], "return_upstream")

    def test_model_blocked_not_promoted(self):
        wp = H.make_p4_wp(self.board, self.task)
        out = dispatch.accept_result(
            self.board, self.task, wp["wp_id"],
            H.result(wp["wp_id"], status="blocked"),
            design=H.complete_design(), merge_gate="H4", envelope=H.ENV, auto=True)
        self.assertEqual(out["status"], "blocked")  # 脚本不得把模型自报失败晋升为 pass
        self.assertFalse(out["merged"])

    def test_dangling_net_pin_rejected(self):
        d = H.complete_design()
        d["expected_netlist"][0]["pins"].append({"device": "U9", "pin": "1"})  # 不存在器件
        out = self._accept(d)
        self.assertEqual(out["status"], "return_upstream")
        self.assertTrue(out.get("id_chain_errors"))

    def test_wp_requirement_coverage(self):
        wp = H.make_p4_wp(self.board, self.task)
        d = H.complete_design()
        d["requirement_refs"] = [r for r in d["requirement_refs"] if r != "R-LOOP"]
        out = dispatch.accept_result(
            self.board, self.task, wp["wp_id"], H.result(wp["wp_id"]),
            design=d, merge_gate="H4", envelope=H.ENV, auto=True)
        self.assertEqual(out["status"], "return_upstream")  # 工作包声明的需求未被设计覆盖
        self.assertFalse(out["merged"])

    def test_decision_requirement_ref_integrity(self):
        bad = store.read_json(H.FIX / "decisions-buck.json")[0]
        bad["requirement_refs"] = ["R-GHOST"]
        store.write_json(self.board / layout.DEC / "D-TOPOLOGY.json", bad)
        out = self._accept(H.complete_design())
        self.assertEqual(out["status"], "return_upstream")
        self.assertTrue(any("R-GHOST" in e for e in out.get("id_chain_errors", [])))

    def test_validator_minitems_minimum(self):
        schema = {"type": "array", "minItems": 1, "items": {"type": "number", "minimum": 0}}
        self.assertTrue(contract.validate([], schema))
        self.assertTrue(contract.validate([-1], schema))
        self.assertEqual(contract.validate([0, 2.5], schema), [])


if __name__ == "__main__":
    unittest.main()