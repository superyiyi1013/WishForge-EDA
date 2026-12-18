import _bootstrap  # noqa: F401
import os
import tempfile
import json
import subprocess
import unittest
from unittest import mock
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
            v = ra.netlist(board / "04-eda" / "01-board", out)
            self.assertEqual(v["parts"], 104)
            self.assertEqual(v["nets"], 50)
            self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()

class TestSessionHygiene(unittest.TestCase):
    """F-19 固化：施工前清理占用目标工程的遗留 cli 会话；user 会话与 closed 不动。"""

    def _run(self, sessions):
        from wishwright.eda import adapter
        calls = []

        def fake(cmd, **kw):
            calls.append(list(cmd))
            if cmd[1:3] == ["session", "list"]:
                return subprocess.CompletedProcess(cmd, 0, json.dumps({"ok": True, "value": sessions}), "")
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"ok": True, "value": {}}), "")

        with mock.patch.object(adapter.subprocess, "run", side_effect=fake):
            closed = adapter.close_stale_sessions("D:/proj/04-eda/01-board", cli="fake.exe")
        return calls, closed

    def test_closes_only_alive_cli_on_target(self):
        sessions = [
            {"sessionId": "s1", "origin": "cli", "status": "alive",
             "path": "D:/proj/04-eda/01-board/wishforge.eprj3"},
            {"sessionId": "s2", "origin": "user", "status": "alive",
             "path": "D:/proj/04-eda/01-board/wishforge.eprj3"},
            {"sessionId": "s3", "origin": "cli", "status": "closed",
             "path": "D:/proj/04-eda/01-board/wishforge.eprj3"},
            {"sessionId": "s4", "origin": "cli", "status": "alive",
             "path": "D:/other/x.eprj3"},
        ]
        calls, closed = self._run(sessions)
        self.assertEqual(closed, ["s1"])
        self.assertTrue(any(c[1:3] == ["session", "close"] and "--destroy" in c and "s1" in c
                            for c in calls))
        self.assertFalse(any("s2" in c or "s3" in c or "s4" in c for c in calls[1:]))

    def test_no_alive_no_close(self):
        calls, closed = self._run([{"sessionId": "s9", "origin": "cli", "status": "closed",
                                    "path": "D:/proj/04-eda/01-board/w.eprj3"}])
        self.assertEqual(closed, [])
        self.assertEqual(len(calls), 1)
