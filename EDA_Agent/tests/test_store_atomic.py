"""状态真源原子写回归：state.json 是唯一恢复依据，写一半崩溃不得损坏旧状态。"""
import _bootstrap  # noqa: F401
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from wishwright.artifacts import store


class TestStoreAtomic(unittest.TestCase):
    def test_roundtrip_no_tmp_leftover(self):
        with tempfile.TemporaryDirectory(prefix="wf-store-") as tmp:
            p = Path(tmp) / "state.json"
            store.write_json(p, {"a": 1})
            self.assertEqual(store.read_json(p), {"a": 1})
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])

    def test_failed_write_keeps_original(self):
        with tempfile.TemporaryDirectory(prefix="wf-store-") as tmp:
            p = Path(tmp) / "state.json"
            store.write_json(p, {"good": True})
            with mock.patch.object(store.json, "dumps", side_effect=RuntimeError("boom")):
                with self.assertRaises(RuntimeError):
                    store.write_json(p, {"bad": True})
            self.assertEqual(store.read_json(p), {"good": True})
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()