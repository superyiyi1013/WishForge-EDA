"""装配线单源回归：hosts/ 生成物必须与能力源重装配逐字节一致，漂移即红。

反例来源：00-codex §6.2（core/hosts/build 分层，生成物只读不手改）。
"""
import _bootstrap  # noqa: F401
import importlib.util
import tempfile
import unittest
from pathlib import Path

from wishwright.paths import AGENT_ROOT

_spec = importlib.util.spec_from_file_location("assemble", AGENT_ROOT / "build" / "assemble.py")
assemble_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(assemble_mod)


class TestAssembleDrift(unittest.TestCase):
    def test_committed_hosts_match_regeneration(self):
        committed = AGENT_ROOT / "hosts"
        with tempfile.TemporaryDirectory(prefix="wf-drift-") as tmp:
            assemble_mod.assemble(Path(tmp))
            for gen in Path(tmp).rglob("*"):
                if not gen.is_file():
                    continue
                rel = gen.relative_to(tmp)
                target = committed / rel
                self.assertTrue(target.exists(), f"生成物缺失: {rel}")
                self.assertEqual(target.read_bytes(), gen.read_bytes(),
                                 f"hosts/ 与能力源漂移: {rel}（运行 assemble.py 重生成）")

    def test_skill_adapter_is_source_not_generated(self):
        p = AGENT_ROOT / "03_skills" / "domain" / "power" / "buck-digital-loop" / "hosts" / "trae.md"
        text = p.read_text(encoding="utf-8")
        self.assertNotIn("由 build/assemble.py 生成", text)  # 转接头是技能源码，不是生成物


if __name__ == "__main__":
    unittest.main()