import _bootstrap  # noqa: F401
import unittest

from wishwright.eda import adapter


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


if __name__ == "__main__":
    unittest.main()