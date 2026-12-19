# F-27 16 指标达成度靠人工判断，无可机验的指标—证据映射

## 现象
ITER-01 两轮验收表的 16 指标状态（通过 9 / 部分 6 / 未执行 1）是人工填的：P1 冻结的
`requirement.json` 里每个指标只有 id/text/kind/source/assumption，**没有验收方法、工况、判据，
也没有绑定到具体证据产物**。P5 出口能机验"连接零差 298/298"，却没有任何脚本能回答
"R-EFF 的 90% 判据由哪份计算/仿真/仪器证据支撑、状态是什么"。
把"没证据/没执行"写成"通过"在引擎侧零阻力——假绿风险从 P5 出口挪到了验收表。

## 复现命令
```
python EDA_Agent/wf.py selftest   # 旧代码 123 绿里没有一条用例能校验指标证据报告
# 旧 requirement-buck.json 的 metrics 没有任何 checks 字段，gates.h1 仍返回 merged
```

## 根因
吸收了历史研究（eda-agent 2026-12-01 施工计划 §3.2、2026-12-02 五阶段验收规格、
2026-12-18 研究成果总结 A/B 双评分）里的「must 指标结构化 checks + 证据报告五态 + 通过数/适用项数」，
但 WishForge 只落到了"连接层"（netdiff），方案/验收层的裁判仍是纸面制度。

## 影响面
- 验收表可以凭印象填"部分/通过"，与产物脱节；
- 需求基线改了（重过 H1）旧验收结论不会自动失效；
- 缺证据、不适用、待实测三类状态没有强制区分。

## 本轮处置（ITER-02，2026-12-19）
- `schemas/requirement.schema.json`：metric 增 `checks`（id/stage/method/condition/criterion）；
- `checks/metrics_evidence.py`：must 指标 checks 校验 + 证据报告机验（五态 passed/failed/missing_evidence/not_executed/not_applicable；passed 须板内真实非空证据或 evidence_id；not_applicable 须 basis；not_executed 须 unverified_reason+plan；报告绑 requirement_hash；漏项/未知/重复/越界证据一律拒）；
- `gates.h1`：冻结前校验 checks 并把 check_ids 写进需求锁；
- `runtime/dispatch._check_build_plan`：P5 出口强制 `03-tasks/*/02-build/metrics-report.json` 且机验通过；
- `__main__.py`：新增 `wf.py metrics-check --report ... --out ...`；
- 回归 `tests/test_iter02_metrics_evidence.py` 25 条（TC-14…TC-17）先对旧代码红（4 fail + 19 error），修后全绿。