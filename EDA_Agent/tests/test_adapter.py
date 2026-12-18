import _bootstrap  # noqa: F401
import os
import tempfile
import unittest
from pathlib import Path

from wishwright.eda import adapter
from wishwright.artifacts import store
from wishwright import layout


class TestAdapter(unittest.TestCase):
    def test_real_disabled(self):
        for fn in (adapter.project_create_verify, adapter.library_resolve,
                   adapter.schematic_batch_write, adapter.netlist_readback,
                   adapter.drc_export, adapter.run_simulation):
            with self.assertRaises(adapter.StaticConstructionError):
                fn()

    def test_offline_double(self):
        d = adapter.OfflineDouble({"B001": {"outcome": "applied", "readback": {"ok": True}, "diff": {}}})
        r = d.apply_batch({"plan_id": "P1"}, "B001")
        self.assertEqual(r["outcome"], "applied")
        self.assertEqual(r["batch_id"], "B001")
        self.assertIn("B001", d.calls)


class TestRealAdapter(unittest.TestCase):
    """真机桥红绿：红=未授权拒执行（离线可跑）；绿=真机读回（WF_REAL=1 才跑）。"""

    def test_red_without_authorization(self):
        with tempfile.TemporaryDirectory(prefix="wf-adp-") as td:
            b = Path(td)
            (b / layout.DESIGN).mkdir(parents=True)
            ra = adapter.RealAdapter(b)
            with self.assertRaises(PermissionError):
                ra.netlist(b, b / "n.json")
            store.write_json(b / layout.DESIGN / "authorization.json",
                             {"status": "awaiting_confirm", "gate": "H4"})
            with self.assertRaises(PermissionError):
                ra.netlist(b, b / "n.json")

    @unittest.skipUnless(os.environ.get("WF_REAL") == "1", "真机集成测试：WF_REAL=1 启用")
    def test_green_real_netlist_readback(self):
        board = Path(__file__).resolve().parents[2] / "Output" / "c7-buck-boost"
        ra = adapter.RealAdapter(board)
        with tempfile.TemporaryDirectory(prefix="wf-adp-g-") as td:
            out = Path(td) / "netlist.json"
            v = ra.netlist(board / "04-eda" / "02-board", out)
            self.assertEqual(v["parts"], 104)
            self.assertEqual(v["nets"], 50)
            self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()