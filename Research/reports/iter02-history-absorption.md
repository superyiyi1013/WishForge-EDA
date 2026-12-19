# ITER-02 · 历史研究吸收记录（eda-agent v4.3 → WishForge-EDA）

- 日期：2026-12-19
- 输入：六份历史研究文档（`C:\Users\11236\Desktop\2026-2027学年\eda-agent\docs\`）
  - 2026-12-01_项目地基与PCB路线施工计划.md
  - 2026-12-02_EDA智能体地基设计-评审稿.md
  - 2026-12-02_五阶段流程与验收规格.md
  - 2026-12-02_原理图首轮试点与验收说明.md
  - 2026-12-03_原理图试点P2整改施工计划.md
  - 2026-12-18_研究成果总结.md
- 历史背景：旧项目走 MCP 服务控嘉立创 EDA（v4.0 判据 → v4.2 判据硬化 → v4.3 证据机械化 →
  五阶段产品流程设计），Buck 真机 111 器件 / 287 引脚零差异；但它自认"离线全绿、真机零数、
  制度在变重"，并留了 13 条可移植内核与"不要带走"清单。

## 1. 资产 × 现状对照（只列判断结论）

| 历史资产 | 来源 | WishForge 现状 | 本轮处置 |
|---|---|---|---|
| 网表唯一裁判、diff=0 / 预期差集、按脚→网集合对账 | 总结 §2/§7-3、§7-2 | 已有（`checks/netdiff.py`，ITER-01） | 不重复造 |
| H4 唯一写入点、哈希锁、上游变→锁失效 | 总结 §7-2 | 已有（design-lock / scheme-lock / stale 传播） | 不重复造 |
| unknown 先回读再分类、不盲重试、补偿不叫回滚 | 总结 §7-4 | 缺（P5/P6 读回状态机还没有 unknown 分支） | 候选，待 P6 读回语义落地时做 |
| must 指标结构化 `checks`（id/stage/method/condition/criterion） | 施工计划 §3.2「方案证据」 | **缺**：requirement metric 只有 id/text/kind/source/assumption | **本轮落码（F-27）** |
| 证据报告五态（通过/未通过/缺证据/待实测/不适用）+ 通过数/适用项数 + 关键项失败阻断 | 验收规格「证据和按影响重审」、试点说明 A/B 双评分 | **缺**：16 指标状态人工填 | **本轮落码（F-27）** |
| 检查记录绑被检版本（`simulationHash` 进 H4 / 锁） | 施工计划 §3.2「版本绑定」、P2 整改 §3 | 部分：锁已有哈希，但指标报告无版本绑定 | **本轮落码**：报告绑 `requirement_hash`，基线一改旧报告失效 |
| 变更按影响重审矩阵（需求→H1、方案/器件/工况→H2S、电气连接→重过 H4） | 验收规格「证据和按影响重审」表 | 部分：`impact.py` 只回 `stages` 列表 | **本轮落码**：`impact.recheck` + `earliest_stage` |
| 网表第二来源（几何并查集独立推连接划分，只比划分不比网名） | 总结 §4 v4.3 | 缺（netdiff 只有"设计 vs 客户端读回"单源） | 候选（需真机连线/几何数据，ITER-03） |
| 每个检查器带"必须失败"负例；warn 起步 0 误拒才升 block；拒绝留痕无 force | 总结 §4 三、§7-10 | 测试已有负例传统；新规则直接 block（本仓尚无 warn 档） | 本轮 28 条新用例全部含负例；warn 档待评估 |
| 8 条反模式（直灌只认 ok:true、逃生阀、文件直写、数量断言、拆门禁、只比字符串 checksum、profile 裁剪、云端托管） | 总结 §6 | 部分已对应（preflight、netdiff 强制、禁 force） | 写入经验 md 备查 |
| 盲评隔离、A/B 双评分、用户介入/返工/耗时/真实 token 计量 | 试点说明 §两项评分/效率计量 | 设计空白（无度量） | 候选（ITER-03+） |
| 旧 EDA 局部坑位（模板拼装/primitiveId/共线/静默期/栅格）、E 编号体系/五处头注/10KB 门等仪式、双轨门叠加、"离线全绿"惯性 | 总结 §7「明确不要带走」 | — | **明确不带走** |

## 2. 本轮落码清单

| 文件 | 改动 |
|---|---|
| `EDA_Agent/schemas/requirement.schema.json` | metric 增可选 `checks[]`（id/stage/method/condition/criterion，stage ∈ P2/P3/P4/P5/post_pilot，method ∈ calculation/simulation/inspection/measurement） |
| `EDA_Agent/schemas/metrics_report.schema.json` | 新增：指标证据报告（report_id / requirement_id / requirement_hash / checks[]） |
| `EDA_Agent/src/wishwright/checks/metrics_evidence.py` | 新增：`frozen_checks` / `validate_requirement_checks` / `evaluate`（五态机验 + 证据落盘校验 + 哈希绑定 + 通过数/适用项数汇总） |
| `EDA_Agent/src/wishwright/checks/gates.py` | `h1` 冻结前校验 must 指标 checks（缺/重复/空判据→rejected），需求锁新增 `check_ids` |
| `EDA_Agent/src/wishwright/runtime/dispatch.py` | `_check_build_plan` P5 出口强制 `03-tasks/*/02-build/metrics-report.json` 且机验通过（缺/造假→return_upstream, field=metrics_evidence） |
| `EDA_Agent/src/wishwright/__main__.py` | 新增子命令 `wf.py metrics-check --report ... [--out ...]`（ok 才写 out，否则退 1） |
| `EDA_Agent/src/wishwright/checks/impact.py` + `schemas/impact.schema.json` | 增 `recheck[]`（scope/return_to/gate/note）与 `earliest_stage`，落"变更按影响重审"矩阵 |
| `EDA_Agent/03_skills/common/result-grading/SKILL.md` | 0.2.0→0.3.0：四态升五态（加 missing_evidence），补 metrics-report 规则与 CLI |
| `EDA_Agent/tests/test_iter02_metrics_evidence.py` | 新增 25 条（TC-14…TC-17），含全部负例 |
| `EDA_Agent/tests/test_impact.py` | 新增 3 条（重审矩阵 P1/P2 起步、未知 ID 无重审） |
| `EDA_Agent/tests/fixtures/requirement-buck.json`、`_helpers.py`、`test_stage_machine.py`、`test_iter01_defenses.py` | 夹具补 checks、P5 用例补 metrics-report 证据 |

## 3. 红→绿

- 旧代码（HEAD `5b89173`）跑 `test_iter02_metrics_evidence.py`：**Ran 25 tests — FAILED (failures=4, errors=19)**
  （典型：`h1` 对缺 checks 的 must 指标返回 merged；`_check_build_plan` 无报告仍 pass；`metrics_evidence` 模块不存在）。
- 新代码全量：`python -X utf8 EDA_Agent/wf.py selftest` → **Ran 151 tests / OK (skipped=1=WF_REAL)**，较上迭代 123 +28。

## 4. 下一步候选（按优先级）

1. **第二来源网表**：独立几何并查集推连接划分，抓"同源同错 diff=0"；需要真机连线/几何导出。
2. **用 F-27 流程重跑一条探针链路**（ITER-03）：让 P1 产出带 checks 的 requirement，P5 产出
   metrics-report.json，把两轮验收表从"人工填"换成"机验输出"。
3. **unknown 语义**与 P6 读回状态机。
4. **真实用量/用户介入/返工计量**（当前预算账本只有模型自报 cost_cny）。