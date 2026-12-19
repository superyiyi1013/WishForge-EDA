---
name: result-grading
scope: common
type: text
version: 0.3.0
---

# 结果分级与诚实报告

## 适用条件
任何检查、审查、交付结论的表述。

## 前置输入
实际执行的检查/测量记录；覆盖范围；冻结需求里的结构化 checks（每个 must 指标至少一条）。

## 方法
1. 五态（ITER-02 吸收历史验收规格）：passed / failed / missing_evidence / not_executed / not_applicable（通过/未通过/缺证据/未执行/不适用）。没真跑过一律 not_executed；缺证据写 missing_evidence，不得写成 passed。
2. 质量分层：设计意图 / 工程与制造输出 / 功能与性能。各层只支持该层结论。
3. 文件齐全 ≠ 功能达标；DRC 通过 ≠ 设计正确；导出成功 ≠ 可投产。
4. 验收范围声明：acceptance_scope / deferred_scope（final_report schema）；saved_export 未通过不得发布。
5. 缺证据列具体工况与下一动作，不写保护性套话，如实呈现原始数值。
6. 指标证据报告（metrics-report.json）逐项挂冻结 check_id：passed 必须带板内真实存在的证据文件（或已登记 evidence_id）；not_applicable 必须写 basis；not_executed 必须写 unverified_reason + plan；must 项 failed 直接阻断。P5 结案前跑 `wf.py metrics-check --report ... --out 03-tasks/<task>/02-build/metrics-report.json`。

## 输出
final_report（final_report schema）：checks 逐项四态 + 分层结论 + 范围声明 + saved_export 状态与哈希。

## 失败处理
证据不足 → 标 not_executed + 替代人工步骤；不得晋升为通过；失败项豁免必须书面（waivers：item/waived_by/basis）。

## 验收
报告每个结论可追到证据或明确标未执行；无假装验证；H5 脚本校验 release 实体与 saved-export；`wf.py metrics-check` 对冻结 checks 全覆盖且无假 passed（漏项/未知/重复/哈希过期/越界证据一律拒绝）。