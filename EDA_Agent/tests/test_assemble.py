import _bootstrap  # noqa: F401
import importlib.util
import tempfile
import unittest
from pathlib import Path

from wishwright.paths import AGENT_ROOT

_spec = importlib.util.spec_from_file_location("assemble", AGENT_ROOT / "build" / "assemble.py")
assemble_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(assemble_mod)


class TestAssemble(unittest.TestCase):
    def test_generate_all(self):
        with tempfile.TemporaryDirectory(prefix="wf-hosts-") as tmp:
            gen = assemble_mod.assemble(Path(tmp))
            self.assertEqual(len(gen), 5)
            self.assertTrue((Path(tmp) / "trae" / "AGENTS.md").exists())
            self.assertTrue((Path(tmp) / "trae" / ".trae" / "rules" / "00-wishforge.md").exists())
            self.assertTrue((Path(tmp) / "doubao" / "session-brief.md").exists())
            self.assertTrue((Path(tmp) / "workbuddy" / "skills-index.md").exists())

    def test_subset(self):
        with tempfile.TemporaryDirectory(prefix="wf-hosts-") as tmp:
            gen = assemble_mod.assemble(Path(tmp), platforms=["doubao"])
            self.assertEqual(len(gen), 1)


if __name__ == "__main__":
    unittest.main()