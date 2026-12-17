import _bootstrap  # noqa: F401
import unittest

from wishwright.demo import run_demo


class TestDemo(unittest.TestCase):
    def test_demo_three_way(self):
        out = run_demo(verbose=False)
        self.assertEqual(out["outcomes"], out["expected"])
        self.assertIsNotNone(out["resume"])


if __name__ == "__main__":
    unittest.main()