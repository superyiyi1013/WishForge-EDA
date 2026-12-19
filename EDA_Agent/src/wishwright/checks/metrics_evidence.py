"""指标—证据可机验映射（ITER-02 吸收历史研究的 F-27 防线）。

历史来源（eda-agent 2026-12-01..18 研究文档）：
- 施工计划 §3.2「方案证据」：must 指标在冻结前写结构化 checks
  （唯一 id / stage / method / condition / criterion），H1 签认时一并冻结。
- 五阶段流程与验收规格「证据和按影响重审」：每条检查记录关联需求、被检版本、
  工况、方法与结果、证据、局限；结果分出 通过/未通过/缺证据/待实测/不适用；
  不适用须有依据，待实测须记录验证方法和阶段。
- 研究成果总结「A/B 双评分」：报「通过数 / 适用项数」，关键项失败直接阻断，
  缺证据不得写成通过。

规则（fail-closed）：
1. must 指标必须有非空 checks；check id 全局唯一，condition/criterion 不得为空。
2. 证据报告必须绑定 requirement_hash（= H1 需求锁哈希）：基线一改，旧报告失效。
3. 报告逐项覆盖冻结的全部 check，不得漏项、未知、重复、或错挂 requirement_id。
4. passed 必须带可解析到板内真实存在文件的证据（或已登记的 evidence_id）；
   空证据 / 不存在 / 越界路径 / 空文件一律判无效——"没证据=通过"是假绿源头。
5. not_applicable 必须给 basis；not_executed 必须给 unverified_reason + plan。
6. must 检查项 failed → blocking（阶段不得结案）；prefer 项 failed 只记录不阻断。
"""
from __future__ import annotations

from pathlib import Path

from .. import layout
from ..artifacts import store
from . import contract

STATUSES = ("passed", "failed", "missing_evidence", "not_executed", "not_applicable")


def frozen_checks(requirement: dict) -> list[dict]:
    """把需求里每个指标下的 checks 摊平为冻结检查项列表（保序）。"""
    out: list[dict] = []
    for m in requirement.get("metrics", []) or []:
        if not isinstance(m, dict):
            continue
        raw = m.get("checks")
        if not isinstance(raw, list):
            continue
        for c in raw:
            if not isinstance(c, dict):
                continue
            out.append({
                "check_id": c.get("id"),
                "requirement_id": m.get("id"),
                "kind": m.get("kind"),
                "stage": c.get("stage"),
                "method": c.get("method"),
                "condition": c.get("condition"),
                "criterion": c.get("criterion"),
            })
    return out


def validate_requirement_checks(requirement: dict) -> list[str]:
    """H1 冻结前的结构化 checks 校验。只在契约已过（字段类型合法）后调用。"""
    errors: list[str] = []
    seen: dict[str, str] = {}
    for m in requirement.get("metrics", []) or []:
        if not isinstance(m, dict):
            errors.append("metrics 含非对象条目")
            continue
        mid = m.get("id")
        raw = m.get("checks")
        checks = [c for c in raw if isinstance(c, dict)] if isinstance(raw, list) else []
        if m.get("kind") == "must" and not checks:
            errors.append(f"必须指标 {mid} 缺结构化验证项 checks（H1 前冻结验收方法）")
        for c in checks:
            cid = c.get("id")
            if not isinstance(cid, str) or not cid.strip():
                errors.append(f"指标 {mid} 的检查项 id 为空")
                continue
            if cid in seen:
                errors.append(f"检查项 ID 重复: {cid}（{seen[cid]} 与 {mid}）")
            else:
                seen[cid] = mid
            for f in ("condition", "criterion"):
                v = c.get(f)
                if not isinstance(v, str) or not v.strip():
                    errors.append(f"检查项 {cid} 缺 {f}（工况/判据不得为空）")
    return errors


def _evidence_id_exists(board: Path, ref: str) -> bool:
    for d in (Path(board) / layout.RESEARCH, Path(board) / layout.REFS):
        if not d.exists():
            continue
        for p in d.glob("*.json"):
            try:
                obj = store.read_json(p)
            except Exception:
                continue
            if isinstance(obj, dict) and obj.get("evidence_id") == ref:
                return True
    return False


def _evidence_ok(board: Path, ref) -> tuple[bool, str]:
    """证据必须是板内真实存在、非空、未越界的文件（或已登记的 evidence_id）。"""
    if not isinstance(ref, str) or not ref.strip():
        return False, "空证据引用"
    board = Path(board)
    cand = Path(ref)
    if not cand.is_absolute():
        cand = board / ref
    try:
        rp = cand.resolve()
        rp.relative_to(board.resolve())
    except (OSError, ValueError):
        return False, f"证据越界（板目录外）: {ref}"
    if not rp.is_file():
        return False, f"证据不存在: {ref}"
    if rp.stat().st_size <= 0:
        return False, f"证据文件为空: {ref}"
    return True, ""


def _fail(errors: list[str]) -> dict:
    return {"ok": False, "status": "return_upstream", "errors": errors,
            "blocking_failed": [], "summary": {}}


def evaluate(board: Path, report: dict, requirement: dict | None = None,
             lock: dict | None = None) -> dict:
    """校验一份指标证据报告。返回 ok / status / errors / blocking_failed / summary。"""
    board = Path(board)
    schema_errs = contract.validate(report, contract.load_schema("metrics_report"))
    if schema_errs:
        return _fail(schema_errs)

    req_path = board / layout.REQ / "requirement.json"
    lock_path = board / layout.REQ / "requirement-lock.json"
    if requirement is None:
        if not req_path.exists():
            return _fail(["缺冻结需求 requirement.json（H1 未过）"])
        requirement = store.read_json(req_path)
    if lock is None:
        if not lock_path.exists():
            return _fail(["缺需求锁 requirement-lock.json（H1 未过）"])
        lock = store.read_json(lock_path)

    errors: list[str] = []
    if req_path.exists():
        if store.sha256_file(req_path) != lock.get("hash"):
            errors.append("需求基线文件与需求锁哈希不一致（基线已变：重过 H1 后重出报告）")
    if report.get("requirement_id") != requirement.get("requirement_id"):
        errors.append("报告 requirement_id 与冻结需求不一致")
    if report.get("requirement_hash") != lock.get("hash"):
        errors.append("报告 requirement_hash 与需求锁不一致（旧报告已失效）")

    frozen = frozen_checks(requirement)
    if not frozen:
        errors.append("需求缺结构化 checks（must 指标未冻结验证方法）")
    by_id = {c["check_id"]: c for c in frozen if isinstance(c["check_id"], str)}
    lock_ids = set(lock.get("check_ids") or [])
    if lock_ids and lock_ids != set(by_id):
        errors.append("需求锁 check_ids 与需求正文 checks 不一致（须重过 H1）")

    seen: set[str] = set()
    status_of: dict[str, str] = {}
    counts = {s: 0 for s in STATUSES}
    blocking: list[str] = []
    for item in report.get("checks", []):
        cid = item.get("check_id")
        if cid in seen:
            errors.append(f"报告检查项重复: {cid}")
            continue
        seen.add(cid)
        if cid not in by_id:
            errors.append(f"报告含未知检查项: {cid}")
            continue
        fc = by_id[cid]
        if item.get("requirement_id") != fc["requirement_id"]:
            errors.append(f"检查项 {cid} 的 requirement_id 与冻结不一致")
        st = item.get("status")
        status_of[cid] = st
        counts[st] = counts.get(st, 0) + 1
        if st == "passed":
            ev = item.get("evidence") or []
            if not ev:
                errors.append(f"检查项 {cid} 标 passed 但无证据（缺证据不得标通过）")
            else:
                for ref in ev:
                    ok, why = _evidence_ok(board, ref)
                    if not ok and _evidence_id_exists(board, ref):
                        ok, why = True, ""
                    if not ok:
                        errors.append(f"检查项 {cid} 证据无效：{why}")
        elif st == "failed":
            if not str(item.get("result") or "").strip():
                errors.append(f"检查项 {cid} 标 failed 但缺 result 说明")
            if fc["kind"] == "must":
                blocking.append(cid)
        elif st == "not_applicable":
            if not str(item.get("basis") or "").strip():
                errors.append(f"检查项 {cid} 标 not_applicable 但缺 basis（不适用须有依据）")
        elif st == "not_executed":
            if not str(item.get("unverified_reason") or "").strip():
                errors.append(f"检查项 {cid} 标 not_executed 但缺 unverified_reason")
            if not str(item.get("plan") or "").strip():
                errors.append(f"检查项 {cid} 标 not_executed 但缺 plan（验证方法与阶段）")

    missing = [cid for cid in by_id if cid not in seen]
    if missing:
        errors.append(f"报告漏项（冻结检查项未覆盖）: {missing}")

    total = len(by_id)
    applicable = total - counts.get("not_applicable", 0)
    passed = counts.get("passed", 0)
    unverified_must = sorted(cid for cid, c in by_id.items()
                             if c["kind"] == "must" and status_of.get(cid) != "passed")
    summary = {"total": total, "reported": len(seen & set(by_id)),
               "passed": passed, "applicable": applicable,
               "passed_ratio": f"{passed}/{applicable}",
               "by_status": counts, "unverified_must": unverified_must}
    ok = not errors and not blocking
    return {"ok": ok, "status": "pass" if ok else "return_upstream",
            "errors": errors, "blocking_failed": blocking, "summary": summary}