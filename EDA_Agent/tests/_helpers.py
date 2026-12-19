"""回归共享夹具：板初始化、基线播种、工作包/结果构造。仅供 tests 使用。"""
import _bootstrap  # noqa: F401
from pathlib import Path

from wishwright.artifacts import store
from wishwright import layout
from wishwright.checks import gates
from wishwright.runtime import dispatch, init_project

FIX = Path(__file__).parent / "fixtures"
ALL8 = ["R-VIN", "R-VOUT", "R-IOUT", "R-EFF", "R-RIPPLE", "R-PROT", "R-UI", "R-LOOP"]
ENV = {"board_cost_cap_cny": 50, "model_cost_cap_cny": 2, "max_layers": 4,
       "destructive_allowed": False, "non_goals": ["射频"], "external_fetch": "ask",
       "board_size_max_cm": {"x_cm": 10, "y_cm": 10}}


def new_board(root: Path, slug: str = "bd", auto: bool = True) -> Path:
    return init_project.init_board(
        slug, root=root, interaction="auto" if auto else "interactive",
        envelope=dict(ENV) if auto else None)


def seed(board: Path):
    """H1 + H2S + 决策账本 + 板级证据（fixture）。"""
    gates.h1(board, store.read_json(FIX / "requirement-buck.json"), auto=True)
    gates.h2s(board, store.read_json(FIX / "scheme-buck.json"), auto=True)
    for d in store.read_json(FIX / "decisions-buck.json"):
        store.write_json(board / layout.DEC / f"{d['decision_id']}.json", d)
    for e in store.read_json(FIX / "evidence-buck.json"):
        store.write_json(board / layout.REFS / f"{e['evidence_id']}.json", e)


def make_p4_wp(board: Path, task: str, **overrides):
    kwargs = dict(stage="P4", role="hardware-design", goal="Buck 设计交接",
                  skill="domain/power/buck-digital-loop",
                  input_versions={"scheme": gates.scheme_lock(board)["version"]},
                  expected_output="design", requirement_refs=list(ALL8))
    kwargs.update(overrides)
    return dispatch.make_wp(board, task, **kwargs)


def result(wp_id: str, stage: str = "P4", status: str = "pass", **kw) -> dict:
    r = {"wp_id": wp_id, "status": status, "stage": stage, "artifacts": [],
         "evidence_refs": [], "unresolved": [], "next_suggestion": "x"}
    r.update(kw)
    return r


def complete_design() -> dict:
    return store.read_json(FIX / "design-buck-complete.json")


def metrics_report(board: Path) -> dict:
    """ITER-02：按冻结需求生成一份全 passed 的指标证据报告（夹具证据 E-U1）。"""
    req = store.read_json(board / layout.REQ / "requirement.json")
    lock = gates.requirement_lock(board)
    checks = []
    for m in req.get("metrics", []):
        for c in m.get("checks", []) or []:
            checks.append({"check_id": c["id"], "requirement_id": m["id"], "status": "passed",
                           "result": "fixture", "evidence": ["E-U1"]})
    return {"report_id": "MER-FIX-1", "requirement_id": req["requirement_id"],
            "requirement_hash": lock["hash"], "checks": checks}