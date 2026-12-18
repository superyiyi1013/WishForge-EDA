"""EDA 适配层 · 静态契约。

真机入口（CLI/客户端/离线工程脚本）在静态施工期**硬禁用**：调用即抛 StaticConstructionError。
OfflineDouble 是组织回归用的测试替身，只回读 fixture 回执，**不是真机 EDA，不写 .eprj3，不跑 DRC/仿真**。
二期接入 easyeda-cli / easyeda-eprj3 时，在此实现真机适配并解除禁用（需 H4 + 工程身份门）。
"""
from pathlib import Path


class StaticConstructionError(RuntimeError):
    """静态施工期禁止真机 EDA / 仿真。"""


class BridgeDownError(RuntimeError):
    """F-22：客户端桥接不可用（未连接/版本不匹配）。入口即拦，不让下游烧失败。"""


REAL_ENABLED = False


def _guard(op: str):
    if not REAL_ENABLED:
        raise StaticConstructionError(
            f"静态施工期禁止执行真机 EDA 操作 '{op}'。二期接入官方技能并过 H4/身份门后启用。")


def project_create_verify(*a, **k):
    _guard("project_create_verify")


def page_info(*a, **k):
    _guard("page_info")


def library_resolve(*a, **k):
    _guard("library_resolve")


def schematic_batch_write(*a, **k):
    _guard("schematic_batch_write")


def netlist_readback(*a, **k):
    _guard("netlist_readback")


def drc_export(*a, **k):
    _guard("drc_export")


def run_simulation(*a, **k):
    _guard("run_simulation")


class OfflineDouble:
    """组织回归测试替身：按 fixture 返回回执，验证批次/恢复逻辑，不触碰真实工程。"""

    def __init__(self, receipts: dict | None = None):
        self.receipts = receipts or {}
        self.calls: list[str] = []

    def apply_batch(self, plan: dict, batch_id: str) -> dict:
        self.calls.append(batch_id)
        r = self.receipts.get(batch_id, {"outcome": "applied", "readback": {}, "diff": {}})
        return {"plan_id": plan.get("plan_id"), "batch_id": batch_id, **r}

    def readback(self, plan: dict) -> dict:
        self.calls.append("readback")
        return {"project_identity": plan.get("project_identity"), "nets": []}


# ================= 二期真机桥（F-06 纠正序产物） =================
import json
import os
import subprocess

from .. import layout
from ..artifacts import store


class RealAdapter:
    """真机 EDA 桥：subprocess 包 easyeda-eprj3-skill 脚本（build/eda）。

    授权门：板级 authorization.json 必须 status=merged（H4 是唯一写入授权点）；
    未授权调用抛 PermissionError（红）。读回类操作同样过门，保持单一授权口径。
    长任务（route/run）由调用方后台+轮询纪律管理（F-16）。
    """

    def __init__(self, board, skill_dir=None):
        self.board = Path(board)
        self.skill = Path(skill_dir) if skill_dir else \
            Path(__file__).resolve().parents[3] / "03_skills" / "easyeda-eprj3-skill"

    def _auth(self):
        p = self.board / layout.DESIGN / "authorization.json"
        if not p.exists():
            raise PermissionError("缺 H4 授权（authorization.json 不存在），真机操作拒执行")
        auth = store.read_json(p)
        if auth.get("status") != "merged":
            raise PermissionError(f"H4 授权状态 {auth.get('status')}，真机操作拒执行")
        return auth

    def _node(self, script, args, timeout=600, json_required=True):
        self._auth()
        self.preflight()
        env = dict(os.environ)
        env.setdefault("LCEDA_PRO_CLI", "D:/anzhuang/lceda-pro/lceda-pro.exe")
        cmd = ["node", str(self.skill / "scripts" / script)] + args
        r = subprocess.run(cmd, cwd=str(self.skill), env=env, capture_output=True,
                           text=True, timeout=timeout, encoding="utf-8", errors="replace")
        txt = (r.stdout or "").strip()
        if not json_required:
            return txt
        start = txt.find("{")
        if start < 0:
            raise RuntimeError(f"{script} 无 JSON 输出: {txt[:200]} {r.stderr[:200]}")
        out = json.loads(txt[start:])
        if not out.get("ok"):
            raise RuntimeError(f"{script} 失败: {out.get('error')}")
        return out.get("value")

    def doctor(self, cli=None):
        """F-22：把 lceda-pro doctor 的 value 拿回来（断连时也返回 dict，不抛）。"""
        exe = cli or os.environ.get("LCEDA_PRO_CLI", "D:/anzhuang/lceda-pro/lceda-pro.exe")
        r = subprocess.run([exe, "doctor"], capture_output=True, text=True,
                           timeout=60, encoding="utf-8", errors="replace")
        txt = r.stdout or ""
        start = txt.find("{")
        if start < 0:
            return {"connected": False, "raw": txt[:200]}
        return json.loads(txt[start:]).get("value") or {}

    def preflight(self):
        """F-22：真机入口统一前置——桥接连通 + 版本匹配，否则抛 BridgeDownError。"""
        info = self.doctor()
        if not info.get("connected"):
            raise BridgeDownError(
                "EDA 客户端桥接未连接（doctor: connected=false"
                f"{', endpoint=' + str(info['endpoint']) if info.get('endpoint') else ''}）。"
                "先 lceda-pro activate 唤醒客户端窗口，再重试；不要用重派工作包的方式试错。")
        if info.get("versionMatch") is False:
            raise BridgeDownError(
                f"CLI 与客户端桥版本不匹配（bridge={info.get('bridgeVersion')}），先升级/对齐版本再施工")
        return info

    def build(self, recipe, outdir, force=False, report=None, schematic_only=False):
        close_stale_sessions(outdir)
        args = ["--design", str(recipe), "--dir", str(outdir)]
        if force:
            args.append("--force")
        if schematic_only:
            args.append("--schematic-only")
        if report:
            args += ["--report", str(report)]
        # F-23：build.js 成功路径打人读文本，机器可读回执在 --report 文件里。
        txt = self._node("build.js", args, timeout=900, json_required=False)
        if report and Path(report).exists():
            return json.loads(Path(report).read_text(encoding="utf-8"))
        start = txt.find("{")
        if start >= 0:
            try:
                return json.loads(txt[start:])
            except json.JSONDecodeError:
                pass
        raise RuntimeError(f"build.js 未产出 --report 回执且 stdout 非 JSON：{txt[:200]}")

    def netlist(self, project_dir, out):
        close_stale_sessions(project_dir)
        return self._node("eda.js", ["netlist", "--dir", str(project_dir), "--out", str(out)],
                          timeout=300)

    def sch_drc(self, project_dir):
        close_stale_sessions(project_dir)
        return self._node("eda.js", ["sch-drc", "--dir", str(project_dir)], timeout=300)

    def run_script(self, project_dir, script, pcb=False, save=False, timeout=900):
        close_stale_sessions(project_dir)
        args = ["run", "--dir", str(project_dir), "--file", str(script),
                "--timeout", str(timeout * 1000)]
        if pcb:
            args.append("--pcb")
        if save:
            args.append("--save")
        return self._node("eda.js", args, timeout=timeout + 60)


def close_stale_sessions(project_dir, cli=None):
    """F-19 固化：施工/读回前清理占用目标工程的遗留 cli 会话。

    遗留 alive 会话持有 .eprj3 双向同步句柄，会使同路径 importChanges 返回 false
    （F-19 实测）。只处置 origin=cli 且 status=alive 且路径匹配者；origin=user 不动。
    CLI 不可达（客户端未启动）时返回空列表，不阻断后续由 build 自行报错。
    """
    exe = cli or os.environ.get("LCEDA_PRO_CLI", "D:/anzhuang/lceda-pro/lceda-pro.exe")
    target = str(Path(project_dir).resolve()).replace("\\", "/").lower()
    try:
        r = subprocess.run([exe, "session", "list"], capture_output=True, text=True,
                           timeout=60, encoding="utf-8", errors="replace")
        txt = (r.stdout or "")
        out = json.loads(txt[txt.find("{"):])
        sessions = out.get("value") or []
    except Exception:
        return []
    closed = []
    for s in sessions:
        if s.get("origin") != "cli" or s.get("status") != "alive":
            continue
        p = (s.get("path") or "").replace("\\", "/").lower()
        if not p or not (target == p or target.startswith(p.rstrip("/") + "/")
                         or p.startswith(target.rstrip("/") + "/")):
            continue
        subprocess.run([exe, "session", "close", "--session", s["sessionId"], "--destroy"],
                       capture_output=True, text=True, timeout=60,
                       encoding="utf-8", errors="replace")
        closed.append(s["sessionId"])
    return closed