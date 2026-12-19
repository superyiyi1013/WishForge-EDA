"""WishForge CLI（静态施工版）。

用法（仓库根）：python EDA_Agent/wf.py <command> ...
或：PYTHONPATH=EDA_Agent/src python -m wishwright <command> ...
命令：init / status / resume / gate / dispatch / accept / impact / watchdog / demo / selftest
边界：不跑真机 EDA 与仿真；demo/selftest 全离线。
"""
import argparse
import json
import sys
from pathlib import Path

from .artifacts import store
from .checks import gates, impact
from . import layout
from .paths import board_dir
from .runtime import dispatch, init_project, state as st, watchdog


def _board(args) -> Path:
    return board_dir(args.slug, Path(args.root) if getattr(args, "root", None) else None)


def _answers(args):
    return store.read_json(Path(args.answers)) if getattr(args, "answers", None) else None


def cmd_init(args):
    envelope = json.loads(args.envelope) if args.envelope else None
    board = init_project.init_board(
        args.slug, mode=args.mode, task_id=args.task_id,
        root=Path(args.root) if args.root else None,
        interaction="auto" if args.auto else "interactive",
        envelope=envelope, name=args.name, open_existing=args.open)
    print(f"板目录就绪: {board}")


def cmd_status(args):
    board = _board(args)
    b = store.read_json(layout.board_file(board))
    task_id = args.task or b["active_task"]
    s = st.load_state(board, task_id)
    print(json.dumps({"board": b, "state": s}, ensure_ascii=False, indent=2))


def cmd_resume(args):
    board = _board(args)
    b = store.read_json(layout.board_file(board))
    task_id = args.task or b["active_task"]
    print(json.dumps(st.resume(board, task_id), ensure_ascii=False, indent=2))


def cmd_gate(args):
    board = _board(args)
    obj = store.read_json(Path(args.file))
    answers = _answers(args)
    if args.gate == "H1":
        out = gates.h1(board, obj, auto=args.auto, answers=answers)
    elif args.gate == "H2S":
        out = gates.h2s(board, obj, auto=args.auto, answers=answers)
    elif args.gate == "H2R":
        out = gates.h2r(board, obj, answers=answers)  # 任何模式不自动豁免
    elif args.gate == "H4":
        env = json.loads(args.envelope) if args.envelope else None
        out = gates.h4(board, obj, envelope=env, auto=args.auto, answers=answers)
    elif args.gate == "H5":
        if not args.release_dir:
            raise SystemExit("H5 需要 --release-dir（releases 下的版本目录）")
        rd = Path(args.release_dir)
        if not rd.is_absolute():
            rd = board / rd
        out = gates.h5(board, rd, obj, auto=args.auto, answers=answers)
    else:
        raise SystemExit(f"暂不支持的门: {args.gate}")
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_dispatch(args):
    board = _board(args)
    b = store.read_json(layout.board_file(board))
    task_id = args.task or b["active_task"]
    iv = json.loads(args.input_versions) if args.input_versions else {}
    refs = json.loads(args.requirement_refs) if args.requirement_refs else None
    out = dispatch.make_wp(board, task_id, args.stage, args.role, args.goal,
                           args.skill, iv, args.expected, requirement_refs=refs)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_accept(args):
    board = _board(args)
    b = store.read_json(layout.board_file(board))
    task_id = args.task or b["active_task"]
    result = store.read_json(Path(args.result))
    design = store.read_json(Path(args.design)) if args.design else None
    env = json.loads(args.envelope) if args.envelope else None
    out = dispatch.accept_result(board, task_id, args.wp, result, design=design,
                                 merge_gate=args.merge_gate, envelope=env,
                                 auto=args.auto, answers=_answers(args))
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_impact(args):
    board = _board(args)
    out = impact.analyze(board, args.changed)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_watchdog(args):
    board = _board(args)
    b = store.read_json(layout.board_file(board))
    task_id = args.task or b["active_task"]
    out = watchdog.assess(board, task_id, timeout_s=args.timeout)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_netdiff(args):
    """F-21：设计↔客户端读回 逐脚比对，写 netdiff.json（P5 出口证据）。"""
    from .checks import netdiff
    design = store.read_json(Path(args.design))
    nl = store.read_json(Path(args.netlist))
    out = netdiff.diff_netlists(design, nl)
    store.write_json(Path(args.out), out)
    print(json.dumps({k: out[k] for k in ("pins", "client_pins", "client_parts", "client_nets",
                                          "nc_unconnected", "match")}, ensure_ascii=False, indent=2))
    print(f"miss={len(out['miss'])} wrong={len(out['wrong'])} extra={len(out['extra'])} -> {args.out}")
    return 0 if out["match"] else 1


def cmd_metrics_check(args):
    """ITER-02（F-27）：指标—证据报告机验；ok 才写出 --out，否则非零退出不落盘。"""
    from .checks import metrics_evidence
    board = _board(args)
    report = store.read_json(Path(args.report))
    out = metrics_evidence.evaluate(board, report)
    print(json.dumps({"ok": out["ok"], "status": out["status"], "summary": out.get("summary", {}),
                      "errors": out.get("errors", []), "blocking_failed": out.get("blocking_failed", [])},
                     ensure_ascii=False, indent=2))
    if out["ok"] and args.out:
        store.write_json(Path(args.out), report)
        print(f"-> {args.out}")
    return 0 if out["ok"] else 1


def cmd_demo(args):
    from .demo import run_demo
    out = run_demo(verbose=True)
    ok = out["outcomes"] == out["expected"]
    print("DEMO", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def cmd_selftest(args):
    import unittest
    from .paths import AGENT_ROOT
    suite = unittest.defaultTestLoader.discover(str(AGENT_ROOT / "tests"), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    res = runner.run(suite)
    return 0 if res.wasSuccessful() else 1


def build_parser():
    p = argparse.ArgumentParser(prog="wishforge", description="WishForge 工程组织运行时（静态版）")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--slug", required=True)
        sp.add_argument("--root", default=None)
        sp.add_argument("--task", default=None)

    sp = sub.add_parser("init"); common(sp)
    sp.add_argument("--mode", default="new", choices=["new", "revise"])
    sp.add_argument("--task-id", dest="task_id", default=None)
    sp.add_argument("--name", default=None)
    sp.add_argument("--auto", action="store_true")
    sp.add_argument("--envelope", default=None)
    sp.add_argument("--open", action="store_true")
    sp.set_defaults(fn=cmd_init)

    sp = sub.add_parser("status"); common(sp); sp.set_defaults(fn=cmd_status)
    sp = sub.add_parser("resume"); common(sp); sp.set_defaults(fn=cmd_resume)

    sp = sub.add_parser("gate"); common(sp)
    sp.add_argument("--gate", required=True, choices=["H1", "H2S", "H2R", "H4", "H5"])
    sp.add_argument("--file", required=True)
    sp.add_argument("--auto", action="store_true")
    sp.add_argument("--envelope", default=None)
    sp.add_argument("--answers", default=None, help="用户答复 JSON 文件（交互门必需）")
    sp.add_argument("--release-dir", dest="release_dir", default=None)
    sp.set_defaults(fn=cmd_gate)

    sp = sub.add_parser("dispatch"); common(sp)
    sp.add_argument("--stage", required=True)
    sp.add_argument("--role", required=True)
    sp.add_argument("--goal", required=True)
    sp.add_argument("--skill", required=True)
    sp.add_argument("--expected", required=True)
    sp.add_argument("--input-versions", dest="input_versions", default=None)
    sp.add_argument("--requirement-refs", dest="requirement_refs", default=None,
                    help="JSON 数组：本工作包服务的需求 ID（P2–P6 必填）")
    sp.set_defaults(fn=cmd_dispatch)

    sp = sub.add_parser("accept"); common(sp)
    sp.add_argument("--wp", required=True)
    sp.add_argument("--result", required=True)
    sp.add_argument("--design", default=None)
    sp.add_argument("--merge-gate", dest="merge_gate", default=None)
    sp.add_argument("--envelope", default=None)
    sp.add_argument("--answers", default=None)
    sp.add_argument("--auto", action="store_true")
    sp.set_defaults(fn=cmd_accept)

    sp = sub.add_parser("impact"); common(sp)
    sp.add_argument("--changed", nargs="+", required=True, help="变更的需求/决策 ID")
    sp.set_defaults(fn=cmd_impact)

    sp = sub.add_parser("watchdog"); common(sp)
    sp.add_argument("--timeout", type=int, default=900)
    sp.set_defaults(fn=cmd_watchdog)

    sp = sub.add_parser("netdiff"); common(sp)
    sp.add_argument("--design", required=True, help="design.json")
    sp.add_argument("--netlist", required=True, help="客户端读回网表 json")
    sp.add_argument("--out", required=True, help="netdiff.json 输出路径")
    sp.set_defaults(fn=cmd_netdiff)

    sp = sub.add_parser("metrics-check"); common(sp)
    sp.add_argument("--report", required=True, help="指标证据报告 metrics-report.json")
    sp.add_argument("--out", default=None, help="机验通过后写出的报告路径")
    sp.set_defaults(fn=cmd_metrics_check)

    sp = sub.add_parser("demo"); sp.set_defaults(fn=cmd_demo)
    sp = sub.add_parser("selftest"); sp.set_defaults(fn=cmd_selftest)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    rc = args.fn(args)
    return rc or 0


if __name__ == "__main__":
    sys.exit(main())