"""阶段机单源回归：stages.yaml 是编排权威，代码前置门不得与其漂移。"""
import _bootstrap  # noqa: F401
import unittest

from wishwright.checks import gates
from wishwright.runtime import workflows


class TestWorkflowsSource(unittest.TestCase):
    def test_stage_ids_match_code(self):
        stages = workflows.load_stages()
        self.assertEqual(set(stages["stages"]), {f"P{i}" for i in range(9)})
        for sid in stages["stages"]:
            self.assertIn(sid, gates.KNOWN_STAGES)
        self.assertEqual(set(gates.KNOWN_STAGES), set(stages["stages"]))

    def test_prerequisites_parsed(self):
        stages = workflows.load_stages()["stages"]
        self.assertIn("requirement_lock", stages["P2"]["prerequisites"])
        self.assertIn("scheme_lock", stages["P4"]["prerequisites"])
        self.assertIn("design_lock", stages["P5"]["prerequisites"])
        self.assertIn("H4", stages["P5"]["gates"])
        self.assertEqual(stages["P3"]["rollback"], "P2")
        self.assertTrue(stages["P3"]["conditional"])


if __name__ == "__main__":
    unittest.main()