import _bootstrap  # noqa: F401
import unittest

from wishwright.checks import contract


class TestContract(unittest.TestCase):
    def test_valid_board(self):
        obj = {"board_id": "b", "name": "b", "mode": "new", "baseline_version": 0,
               "active_task": None, "eda_path": "eda/", "interaction": "auto"}
        self.assertEqual(contract.validate(obj, contract.load_schema("board")), [])

    def test_missing_required(self):
        errs = contract.validate({"board_id": "b"}, contract.load_schema("board"))
        self.assertTrue(any("name" in e for e in errs))

    def test_enum(self):
        obj = {"board_id": "b", "name": "b", "mode": "wrong", "baseline_version": 0,
               "active_task": None, "eda_path": "eda/", "interaction": "auto"}
        errs = contract.validate(obj, contract.load_schema("board"))
        self.assertTrue(any("枚举" in e for e in errs))

    def test_type_array(self):
        errs = contract.validate("notarray", {"type": "array"})
        self.assertTrue(errs)

    def test_nested_items(self):
        schema = contract.load_schema("requirement")
        # 契约强化：假设标记为必填（P1 退出判据 every_metric_has_id_source_assumption）
        obj = {"requirement_id": "r", "version": 1,
               "metrics": [{"id": "R-1", "text": "t", "kind": "must", "source": "s",
                            "assumption": False}]}
        self.assertEqual(contract.validate(obj, schema), [])
        bad = {"requirement_id": "r", "version": 1, "metrics": [{"id": "R-1"}]}
        self.assertTrue(contract.validate(bad, schema))


if __name__ == "__main__":
    unittest.main()