import _bootstrap  # noqa: F401
import unittest
from pathlib import Path

from wishwright.artifacts import store
from wishwright.checks import design_check, id_chain

FIX = Path(__file__).parent / "fixtures"
REQ_IDS = {"R-VIN", "R-VOUT", "R-IOUT", "R-EFF", "R-RIPPLE", "R-PROT", "R-UI", "R-LOOP"}
DEC_IDS = {"D-TOPOLOGY", "D-SAMPLING", "D-CONTROL", "D-PROTECTION"}
EV_IDS = {"E-U1", "E-L1", "E-COUT", "E-SENSE"}


class TestChecks(unittest.TestCase):
    def test_three_way(self):
        cases = {"complete": "pass", "display-only": "return_upstream",
                 "missing-evidence": "verify_gap"}
        for name, expected in cases.items():
            d = store.read_json(FIX / f"design-buck-{name}.json")
            out = design_check.check_design(d, REQ_IDS)
            self.assertEqual(out["status"], expected, name)

    def test_id_chain_ok(self):
        d = store.read_json(FIX / "design-buck-complete.json")
        self.assertEqual(id_chain.check_id_chain(d, REQ_IDS, DEC_IDS, EV_IDS), [])

    def test_id_chain_broken(self):
        d = store.read_json(FIX / "design-buck-complete.json")
        d["requirement_refs"].append("R-NOT-EXIST")
        d["decision_refs"].append("D-NOT-EXIST")
        errs = id_chain.check_id_chain(d, REQ_IDS, DEC_IDS, EV_IDS)
        self.assertTrue(any("R-NOT-EXIST" in e for e in errs))
        self.assertTrue(any("D-NOT-EXIST" in e for e in errs))


if __name__ == "__main__":
    unittest.main()