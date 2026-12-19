"""ITER-01 进化回归（F-20…F-26）。

每条用例对应一个第一轮失败类，先对旧代码红、修后绿：
- F-20 TC-01 仿真交叉验证必须有"导通子集口径"函数与 basis 字段
- F-21 TC-02..07 读回零差必须有引擎实现，且 P5 不读回不得 pass
- F-22 TC-08 真机前置必须预检桥接
- F-23 TC-09 build 以 report 文件为结构化回执（stdout 是文本）
- F-24 TC-10 批次计划网络名大小写不敏感
- F-25 TC-11/12 契约六目录导出 + 单工程断言
- F-26 TC-13 几何复用必须器件集一致
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "EDA_Agent" / "src"))

from wishwright import layout                                    # noqa: E402
from wishwright.scaffold import buck_boost as bb                # noqa: E402
from wishwright.checks import netdiff                           # noqa: E402
from wishwright.runtime import dispatch                          # noqa: E402
from wishwright.scaffold import design_to_build                  # noqa: E402
from wishwright.scaffold import export_contract                  # noqa: E402


def _design(nets):
    """最小设计：网络→(ref,pin) 列表。"""
    return {"expected_netlist": [{"net": n, "pins": [{"device": r, "pin": p} for r, p in pins]}
                                 for n, pins in nets]}


def _netlist(parts):
    """客户端读回最小形态：ref→{pin: net}。"""
    return {"parts": [{"ref": r, "pins": pins} for r, pins in parts]}


class TC01SimulationBasis(unittest.TestCase):
    """F-20：交叉验证口径必须显式。"""

    def test_subset_eta_exists_and_matches_sim(self):
        self.assertTrue(hasattr(bb, "conduction_subset_eta"),
                        "缺 conduction_subset_eta：交叉验证只能按全损口径误比")
        v, vout, iout = 12.6, 3.3, 7.27
        subset = bb.conduction_subset_eta(v, vout, iout)
        sim = bb.simulate_steady(v, vout, iout)
        self.assertLess(abs(sim["eta_sim"] - subset) * 100, 3.0,
                        "仿真空载上界与导通子集口径应 <3pp")
        full = bb.loss_breakdown(v, vout, iout)["eta"]
        self.assertGreater((subset - full) * 100, 3.0,
                           "子集效率必须明显高于全损效率，口径不可混用")
        self.assertEqual(sim.get("eta_basis"), "conduction_subset")


class TC02NetdiffCore(unittest.TestCase):
    """F-21：读回零差判据必须有实现。"""

    def test_match(self):
        d = _design([("GND", [("U1", "1"), ("U2", "2")]), ("nCE", [("U1", "3")])])
        n = _netlist([("U1", {"1": "GND", "3": "NCE"}), ("U2", {"2": "gnd"})])
        r = netdiff.diff_netlists(d, n)
        self.assertTrue(r["match"], r)
        self.assertEqual(r["pins"], 3)
        self.assertEqual((len(r["miss"]), len(r["wrong"]), len(r["extra"])), (0, 0, 0))

    def test_miss_detected(self):
        d = _design([("GND", [("U1", "1"), ("U2", "2")])])
        n = _netlist([("U1", {"1": "GND"})])
        r = netdiff.diff_netlists(d, n)
        self.assertFalse(r["match"])
        self.assertEqual(len(r["miss"]), 1)

    def test_wrong_detected(self):
        d = _design([("GND", [("U1", "1")])])
        n = _netlist([("U1", {"1": "VCC"})])
        r = netdiff.diff_netlists(d, n)
        self.assertFalse(r["match"])
        self.assertEqual(len(r["wrong"]), 1)

    def test_extra_detected(self):
        d = _design([("GND", [("U1", "1")])])
        n = _netlist([("U1", {"1": "GND", "2": "VCC"})])
        r = netdiff.diff_netlists(d, n)
        self.assertFalse(r["match"])
        self.assertEqual(len(r["extra"]), 1)

    def test_nc_unconnected_not_a_diff(self):
        d = _design([("GND", [("U1", "1")])])
        n = _netlist([("U1", {"1": "GND", "2": ""})])
        r = netdiff.diff_netlists(d, n)
        self.assertTrue(r["match"])
        self.assertEqual(r["nc_unconnected"], 1)


class TC08Preflight(unittest.TestCase):
    """F-22：桥接断连必须在入口就拦。"""

    def _adapter(self, doctor_value):
        from wishwright.eda.adapter import RealAdapter
        ad = RealAdapter(Path(tempfile.mkdtemp()), skill_dir=Path("."))
        ad.doctor = lambda: doctor_value
        return ad

    def test_disconnected_raises(self):
        from wishwright.eda.adapter import BridgeDownError
        ad = self._adapter({"connected": False, "bridgeVersion": None, "endpoint": "X"})
        with self.assertRaises(BridgeDownError):
            ad.preflight()

    def test_version_mismatch_raises(self):
        from wishwright.eda.adapter import BridgeDownError
        ad = self._adapter({"connected": True, "versionMatch": False, "bridgeVersion": "4.0"})
        with self.assertRaises(BridgeDownError):
            ad.preflight()

    def test_connected_ok(self):
        ad = self._adapter({"connected": True, "versionMatch": True, "bridgeVersion": "4.1.123"})
        self.assertTrue(ad.preflight()["connected"])


class TC09BuildReportContract(unittest.TestCase):
    """F-23：build.js 打文本，结构化回执在 --report 文件。"""

    def test_text_stdout_with_report_file(self):
        from wishwright.eda import adapter as A
        tmp = Path(tempfile.mkdtemp())
        report = tmp / "report.json"
        orig = A.subprocess.run

        def fake_run(cmd, **kw):
            if "--report" in cmd:
                Path(cmd[cmd.index("--report") + 1]).write_text(
                    json.dumps({"name": "x", "erc": {"errors": []}}), encoding="utf-8")
            return SimpleNamespace(stdout="created x at ...\nschematic: 104 parts\n", stderr="")

        A.subprocess.run = fake_run
        try:
            ad = A.RealAdapter(tmp, skill_dir=Path("."))
            ad._auth = lambda: {"status": "merged"}
            ad.preflight = lambda: {"connected": True}
            out = ad.build(str(tmp / "recipe.json"), tmp / "proj", report=report)
            self.assertEqual(out["name"], "x")
        finally:
            A.subprocess.run = orig

    def test_missing_report_is_error(self):
        from wishwright.eda import adapter as A
        tmp = Path(tempfile.mkdtemp())
        orig = A.subprocess.run
        A.subprocess.run = lambda cmd, **kw: SimpleNamespace(stdout="created\n", stderr="")
        try:
            ad = A.RealAdapter(tmp, skill_dir=Path("."))
            ad._auth = lambda: {"status": "merged"}
            ad.preflight = lambda: {"connected": True}
            with self.assertRaises(RuntimeError):
                ad.build(str(tmp / "recipe.json"), tmp / "proj", report=tmp / "nope.json")
        finally:
            A.subprocess.run = orig


class TC10BuildPlanCase(unittest.TestCase):
    """F-24：批次计划网络名校验不得区分大小写。"""

    def _board(self, nets, expected_nets, netdiff_ok=True):
        b = Path(tempfile.mkdtemp())
        (b / layout.DESIGN).mkdir(parents=True)
        (b / layout.DESIGN / "design.json").write_text(json.dumps(
            {"design_id": "D", "version": 1, "expected_netlist": [{"net": n, "pins": []} for n in nets]}),
            encoding="utf-8")
        (b / layout.DESIGN / "design-lock.json").write_text(
            json.dumps({"version": 1, "hash": "h"}), encoding="utf-8")
        (b / layout.DESIGN / "authorization.json").write_text(
            json.dumps({"gate": "H4", "design_version": 1, "status": "merged"}), encoding="utf-8")
        # ITER-02：P5 出口新增指标证据报告（F-27），同权要求冻结需求 + 报告
        import hashlib
        req_dir = b / layout.REQ
        req_dir.mkdir(parents=True)
        req = {"requirement_id": "REQ-T", "version": 1, "metrics": [
            {"id": "R-VIN", "text": "t", "kind": "must", "source": "t", "assumption": False,
             "checks": [{"id": "CK-1", "stage": "P3", "method": "calculation",
                         "condition": "c", "criterion": "x"}]}]}
        (req_dir / "requirement.json").write_text(json.dumps(req), encoding="utf-8")
        h = hashlib.sha256((req_dir / "requirement.json").read_bytes()).hexdigest()
        (req_dir / "requirement-lock.json").write_text(
            json.dumps({"version": 1, "hash": h, "check_ids": ["CK-1"]}), encoding="utf-8")
        if netdiff_ok:
            build = b / "03-tasks" / "t1" / "02-build"
            build.mkdir(parents=True)
            (build / "netdiff.json").write_text(
                json.dumps({"match": True, "pins": 1, "miss": [], "wrong": [], "extra": []}),
                encoding="utf-8")
            ev = b / "02-evidence" / "note.txt"
            ev.parent.mkdir(parents=True)
            ev.write_text("evidence", encoding="utf-8")
            report = {"report_id": "MER-1", "requirement_id": "REQ-T", "requirement_hash": h,
                      "checks": [{"check_id": "CK-1", "requirement_id": "R-VIN", "status": "passed",
                                  "result": "ok", "evidence": ["02-evidence/note.txt"]}]}
            (build / "metrics-report.json").write_text(json.dumps(report), encoding="utf-8")
        return b

    def _plan(self, expected_nets):
        return {"plan_id": "p", "project_identity": "x", "design_version": 1,
                "authorization": {"gate": "H4", "design_version": 1},
                "batches": [{"batch_id": "B1", "actions": [], "expected_nets": expected_nets}]}

    def test_case_insensitive(self):
        b = self._board(["nCE", "INTn"], None)
        out = dispatch._check_build_plan(b, self._plan(["NCE", "INTN"]))
        self.assertEqual(out["status"], "pass", out)

    def test_requires_netdiff_evidence(self):
        b = self._board(["GND"], None, netdiff_ok=False)
        out = dispatch._check_build_plan(b, self._plan(["GND"]))
        self.assertEqual(out["status"], "return_upstream", out)
        self.assertEqual(out["gap"]["field"], "netlist_diff")


class TC11ExportContract(unittest.TestCase):
    """F-25：契约六目录必须有确定性导出层。"""

    def _engine_board(self, with_board=True):
        b = Path(tempfile.mkdtemp()) / "_engine"
        for sub in (layout.REQ, layout.DEC, layout.SCHEME, layout.DESIGN,
                    layout.EDA, layout.RELEASES):
            (b / sub).mkdir(parents=True)
        (b / layout.REQ / "requirement.json").write_text("{}", encoding="utf-8")
        (b / layout.SCHEME / "architecture.json").write_text("{}", encoding="utf-8")
        (b / layout.DESIGN / "design.json").write_text("{}", encoding="utf-8")
        proj = b / layout.EDA / "01-board"
        (proj / "sch").mkdir(parents=True)
        if with_board:
            (proj / "b.eprj3").write_text("{}", encoding="utf-8")
        return b

    def test_six_dirs_created(self):
        b = self._engine_board()
        out = b.parent
        res = export_contract.export_board(b, out)
        for name in export_contract.CONTRACT_DIRS:
            self.assertTrue((out / name).is_dir(), name)
        self.assertTrue((out / "05-eda" / "01-board" / "b.eprj3").exists())
        self.assertEqual(len(res["projects"]), 1)

    def test_process_board_rejected(self):
        b = self._engine_board()
        (b / layout.EDA / "02-probe").mkdir(parents=True)
        (b / layout.EDA / "02-probe" / "p.eprj3").write_text("{}", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            export_contract.export_board(b, b.parent)


class TC13GeometryGuard(unittest.TestCase):
    """F-26：几何复用必须器件集一致。"""

    def _design(self, refs):
        return {"devices": [{"refdes": r, "package": "C0805", "pins": {"1": "a", "2": "b"},
                             "lib_id": "preset:C0805"} for r in refs],
                "expected_netlist": []}

    def _recipe(self, refs):
        return {"parts": [{"id": r, "pins": {}} for r in refs]}

    def test_missing_part_rejected(self):
        with self.assertRaises(SystemExit):
            design_to_build.geometry_guard(self._design(["R1", "R2"]), self._recipe(["R1"]))

    def test_equal_set_ok(self):
        self.assertEqual(design_to_build.geometry_guard(
            self._design(["R1", "R2"]), self._recipe(["R1", "R2"])), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)