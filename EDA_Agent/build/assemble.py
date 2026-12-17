#!/usr/bin/env python3
"""装配线：从能力源生成各宿主工程骨架（hosts/ 为生成物，勿手改）。

A 级宿主（trae/qoder/dsh）：装 AGENTS.md + 规则索引（引用 core 角色/技能，不复制正文）。
B 级宿主（doubao/workbuddy）：贴开场任务书 + 技能索引。
能力源只维护一份；加平台改 build/hosts.json，不改本脚本逻辑。

运行：python EDA_Agent/build/assemble.py [--out <dir>]
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parents[1]


def load_hosts():
    return json.loads((AGENT_ROOT / "build" / "hosts.json").read_text(encoding="utf-8"))


def _skill_index() -> str:
    lines = ["# 技能索引（正文在能力源，按需加载，一次一个主技能）", ""]
    idx = AGENT_ROOT / "03_skills" / "INDEX.md"
    if idx.exists():
        lines.append(idx.read_text(encoding="utf-8"))
    return "\n".join(lines)


def _role_index() -> str:
    lines = ["# 角色卡索引（派活才起）", ""]
    for p in sorted((AGENT_ROOT / "02_agents").glob("*.md")):
        lines.append(f"- {p.stem}: 02_agents/{p.name}")
    return "\n".join(lines)


def assemble(out_root: Path | None = None, platforms=None) -> list[Path]:
    cfg = load_hosts()
    out_root = Path(out_root) if out_root else AGENT_ROOT / "hosts"
    src = cfg["source"]
    agents_text = (AGENT_ROOT / src["agents"]).read_text(encoding="utf-8")
    brief_text = (AGENT_ROOT / src["brief"]).read_text(encoding="utf-8")
    generated = []
    for name, p in cfg["platforms"].items():
        if platforms and name not in platforms:
            continue
        host = out_root / name
        host.mkdir(parents=True, exist_ok=True)
        (host / "README.md").write_text(
            f"# {name} 宿主骨架（生成物，勿手改）\n\n"
            f"级别：{p['tier']}　子代理：{p.get('subagent')}\n"
            f"由 build/assemble.py 从能力源生成。整份复制到目标板工程目录后生效。\n"
            f"能力源正文在 EDA_Agent/，此处只放常驻约束与加载索引，避免复制漂移。\n",
            encoding="utf-8")
        if p["tier"] == "A":
            (host / p["entry"]).write_text(agents_text, encoding="utf-8")
            rule_dir = host / p["rule_dir"]
            rule_dir.mkdir(parents=True, exist_ok=True)
            (rule_dir / "00-wishforge.md").write_text(
                agents_text + "\n\n---\n\n" + _role_index() + "\n\n" + _skill_index(),
                encoding="utf-8")
        else:
            (host / "session-brief.md").write_text(brief_text, encoding="utf-8")
            (host / "skills-index.md").write_text(_skill_index(), encoding="utf-8")
            (host / "roles-index.md").write_text(_role_index(), encoding="utf-8")
        generated.append(host)
    return generated


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--platforms", nargs="*", default=None)
    args = ap.parse_args(argv)
    gen = assemble(Path(args.out) if args.out else None, args.platforms)
    for g in gen:
        print(f"生成宿主骨架: {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())