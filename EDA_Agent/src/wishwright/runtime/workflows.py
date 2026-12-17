"""stages.yaml 单源读取：编排权威在 YAML，代码前置门不得与其漂移。

受限行解析器，只取编排需要的字段（id/prerequisites/gates/rollback/conditional）。
文件结构超出本子集时抛错，由 test_workflows_source 兜底——宁可红，不可静默漂移。
"""
import re

from ..paths import WORKFLOW_DIR

_LIST_KEYS = ("prerequisites", "gates", "inputs", "outputs", "exit", "focus")


def _parse_flow_list(s: str) -> list:
    s = s.strip()
    if s in ("[]", ""):
        return []
    if s.startswith("[") and s.endswith("]"):
        return [x.strip().strip("'\"") for x in s[1:-1].split(",") if x.strip()]
    raise ValueError(f"stages.yaml 列表超出受限子集: {s!r}")


def load_stages() -> dict:
    text = (WORKFLOW_DIR / "stages.yaml").read_text(encoding="utf-8")
    stages: dict = {}
    cur = None
    in_stages = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if line.startswith("stages:"):
            in_stages = True
            continue
        if in_stages and re.match(r"^[a-z_]+:", line):
            in_stages = False  # gates: / dispatch_rules: 等后续段
        if not in_stages:
            continue
        m = re.match(r"^  - id: (P\d+)\s*$", line)
        if m:
            cur = {"id": m.group(1), "prerequisites": [], "gates": [],
                   "rollback": None, "conditional": False}
            stages[cur["id"]] = cur
            continue
        if cur is None:
            continue
        m = re.match(r"^    (\w+): (.*)$", line)
        if not m:
            continue
        k, v = m.group(1), m.group(2).strip()
        if k in _LIST_KEYS:
            cur[k] = _parse_flow_list(v)
        elif k == "rollback":
            cur[k] = None if v == "null" else v
        elif k == "conditional":
            cur[k] = v == "true"
    expected = {f"P{i}" for i in range(9)}
    if set(stages) != expected:
        raise ValueError(f"stages.yaml 阶段集合异常: {sorted(stages)}（应为 P0–P8）")
    return {"stages": stages}