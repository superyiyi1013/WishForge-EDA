"""WishForge CLI（静态施工版）。

用法（仓库根）：python EDA_Agent/wf.py <command> ...
或：PYTHONPATH=EDA_Agent/src python -m wishwright <command> ...
命令：init / status / resume / gate / dispatch / accept / demo / selftest
边界：不跑真机 EDA 与仿真；demo/selftest 全离线。
"""
import argparse
import json
import sys
from pathlib import Path

from .artifacts import store
from .checks import gates
from .paths import board_dir
from .runtime import dispatch, init_project, state as st


def _board(args) -> Path:
    return board_dir(args.slug, Path(args.root) if getattr(args, "root", None) else None)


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
    b = store.read_json(board / "board.json")
    task_id = args.task or b["active_task"]
    s = st.load_state(board, task_id)
    print(json.dumps({"board": b, "state": s}, ensure_ascii=False, indent=2))


def cmd_resume(args):
    board = _board(args)
    b = store.read_json(board / "board.json")
    task_id = args.task or b["active_task"]
    print(json.dumps(st.resume(board, task_id), ensure_ascii=False, indent=2))


def cmd_gate(args):
    board = _board(args)
    obj = store.read_json(Path(args.file))
    if args.gate == "H1":
        out = gates.h1(board, obj, auto=args.auto)
    elif args.gate == "H2S":
        out = gates.h2s(board, obj, auto=args.auto)
    elif args.gate == "H4":
        env = json.loads(args.envelope) if args.envelope else None
        out = gates.h4(board, obj, envelope=env, auto=args.auto)
    else:
        raise SystemExit(f"暂不支持的門: {args.gate}（H5 需 release 与报告）")
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_dispatch(args):
    board = _board(args)
    b = store.read_json(board / "board.json")
    task_id = args.task or b["active_task"]
    iv = json.loads(args.input_versions) if args.input_versions else {}
    out = dispatch.make_wp(board, task_id, args.stage, args.role, args.goal,
                           args.skill, iv, args.expected)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_accept(args):
    board = _board(args)
    b = store.read_json(board / "board.json")
    task_id = args.task or b["active_task"]
    result = store.read_json(Path(args.result))
    design = store.read_json(Path(args.design)) if args.design else None
    env = json.loads(args.envelope) if args.envelope else None
    out = dispatch.accept_result(board, task_id, args.wp, result, design=design,
                                 merge_gate=args.merge_gate, envelope=env, auto=args.auto)
    print(json.dumps(out, ensure_ascii=False, indent=2))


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
    sp.add_argument("--gate", required=True, choices=["H1", "H2S", "H4"])
    sp.add_argument("--file", required=True)
    sp.add_argument("--auto", action="store_true")
    sp.add_argument("--envelope", default=None)
    sp.set_defaults(fn=cmd_gate)

    sp = sub.add_parser("dispatch"); common(sp)
    sp.add_argument("--stage", required=True)
    sp.add_argument("--role", required=True)
    sp.add_argument("--goal", required=True)
    sp.add_argument("--skill", required=True)
    sp.add_argument("--expected", required=True)
    sp.add_argument("--input-versions", dest="input_versions", default=None)
    sp.set_defaults(fn=cmd_dispatch)

    sp = sub.add_parser("accept"); common(sp)
    sp.add_argument("--wp", required=True)
    sp.add_argument("--result", required=True)
    sp.add_argument("--design", default=None)
    sp.add_argument("--merge-gate", dest="merge_gate", default=None)
    sp.add_argument("--envelope", default=None)
    sp.add_argument("--auto", action="store_true")
    sp.set_defaults(fn=cmd_accept)

    sp = sub.add_parser("demo"); sp.set_defaults(fn=cmd_demo)
    sp = sub.add_parser("selftest"); sp.set_defaults(fn=cmd_selftest)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    rc = args.fn(args)
    return rc or 0


if __name__ == "__main__":
    sys.exit(main())