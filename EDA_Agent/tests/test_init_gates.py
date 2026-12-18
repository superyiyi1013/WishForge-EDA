import _bootstrap  # noqa: F401
import _helpers as H
import tempfile
import unittest
from pathlib import Path

from wishwright.artifacts import store
from wishwright import layout
from wishwright.checks import gates
from wishwright.runtime import init_project


class TestInitGates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="wf-test-")
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_init_structure(self):
        board = init_project.init_board("b1", root=self.root, interaction="auto",
                                        envelope=dict(H.ENV))
        for sub in [layout.REQ, layout.SCHEME, layout.DESIGN, layout.DEC,
                    layout.RESEARCH, layout.REFS, layout.EDA, layout.RELEASES,
                    f"{layout.TASKS}/b1-t1/{layout.STAGES}", f"{layout.TASKS}/b1-t1/{layout.BUILD}",
                    f"{layout.TASKS}/b1-t1/{layout.JOURNAL}"]:
            self.assertTrue((board / sub).exists(), sub)
        self.assertTrue((board / layout.BOARD_FILE).exists())
        self.assertTrue(layout.state_file(board, "b1-t1").exists())

    def test_same_name_refused(self):
        init_project.init_board("b2", root=self.root)
        with self.assertRaises(FileExistsError):
            init_project.init_board("b2", root=self.root)
        b = init_project.init_board("b2", root=self.root, open_existing=True)
        self.assertTrue((b / layout.BOARD_FILE).exists())

    def test_prereq_and_locks(self):
        board = init_project.init_board("b3", root=self.root)
        ok, reason = gates.check_prereq(board, "P4")
        self.assertFalse(ok)
        req = store.read_json(Path(__file__).parent / "fixtures/requirement-buck.json")
        gates.h1(board, req, auto=True)
        self.assertIsNotNone(gates.requirement_lock(board))
        ok, _ = gates.check_prereq(board, "P2")
        self.assertTrue(ok)
        ok, reason = gates.check_prereq(board, "P4")
        self.assertFalse(ok)  # 还缺方案锁
        scheme = store.read_json(Path(__file__).parent / "fixtures/scheme-buck.json")
        gates.h2s(board, scheme, auto=True)
        ok, _ = gates.check_prereq(board, "P4")
        self.assertTrue(ok)
        ok, _ = gates.check_prereq(board, "P5")
        self.assertFalse(ok)  # 缺设计锁+H4

    def test_envelope(self):
        # 信封分账：板级成本（BOM）与模型调用成本各自上限（契约修正，检验意图不变）
        env = dict(H.ENV)
        self.assertTrue(gates.envelope_allows(env, {"board_cost_cny": 1, "layers": 2})[0])
        self.assertFalse(gates.envelope_allows(env, {"board_cost_cny": 55})[0])
        self.assertFalse(gates.envelope_allows(env, {"layers": 6})[0])
        self.assertFalse(gates.envelope_allows(env, {"destructive": True})[0])
        self.assertFalse(gates.envelope_allows({}, {})[0])


if __name__ == "__main__":
    unittest.main()