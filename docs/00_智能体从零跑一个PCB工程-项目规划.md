#  WishForge-EDA · 愿造智能体从零跑一个PCB工程规划

## 面向嘉立创 EDA 的低成本、可验证、许愿式硬件开发智能体
> **用最贵的模型和无限重试换一块简单板，不算可复制的工程能力。**

## 项目背景：
随着人工智能 Agent、EDA开放接口和快速打样制造的发展，硬件开发正在从人工绘制原理图和 PCB，向 “需求驱动、AI 编排、工具执行、数据验证” 的协同模式演进。嘉立创 EDA 等国产工具与相关 Skill、MCP 服务，使智能体能够，基于官方库获取真实引脚、封装和几何坐标，在二维工程空间中完成布局布线，并通过格式、电气、版面、铜皮和设计意图等检查发现错误、辅助修复，最终导出可制造文件。
嘉立创 EDA 专业版官方文档明确：客户端内置命令行客户端（CLI）与本地桥接服务，可用 lceda-pro --mcp stdio（接本地 Agent）或 --mcp http（接远程 Agent）直接作为 MCP 服务器运行。官方给出的 Agent 提示词模板就是完整流程："创建工程 → 绘制原理图 → 绘制 PCB → 检查 DRC → 输出制造文件和报告 → PCB 下单" 。
官方简介页原话：提供扩展 API、完整 API 文档、SDK，"可以通过脚本或 AI 直接操作客户端，完成工程从 0 到 1 到输出制造文件再到生产的全流程应用"；140 万+官方器件库直接对接立创商城实时库存与价格；.eprj3 文本工程格式"Git 与 AI 工具可以直接读取或编辑" 。

AI 已经能通过接入官方的CLI、skill画 PCB 了 —— 但生成一个能跑起来的PCB工程的代价很高：需要最强的模型、大量的重试、较长的等待，才换回一块能用的、简单的PCB板。
> 我们研究的是 最便宜的模型，能画出多复杂的板？

> 计划接入的全球模型厂商：DeepSeek harness、Codex、Trae code、Workbuddy、Opencode、商汤小浣熊、豆包桌面端、Qoder、CodeArts、VS Code

> 本项目希望验证：以 **DeepSeek V4.1 Flash 1017** 模型为**成本与能力基线**，通过需求归一、状态机编排、agents预设、领域技能、EDA 工具执行、仿真校验、自动修复和增量变更控制，国产模型能否在 **2–6 层常规 PCB** 范围内，以更低 token 成本、更少人工打断和可追溯的工程过程，完成从产品意图到可制造设计文件的完整闭环。

> 设计的边界：2–6 层 PCB 的完整设计和交付。

> **约束** ：1.不自建器件、库，仅使用官方库。2.指定用CLI和eprj3工程格式。






## 一页摘要

WishForge-EDA 面向个人开发者、小型硬件团队、学生和硬件原型场景，探索一种 "**用户描述愿望，AI 组织工程过程，工具保证设计结果**" 的硬件开发方式。
将其拆成可定义、可执行、可检查、可复现的工程链路：

```
愿望 / 灵感 / 半截需求 / 规格书
→ 需求挖掘、归一与冻结
→ 方案架构与工程预算
→ 关键仿真与参数收敛
→ 器件选型与原理图
→ PCB 布局布线与规则检查
→ 制造文件输出
→ 需求变更下的增量修改与复验
```

系统计划以嘉立创 EDA 的 MCP、Skill、CLI 或其他可获得的官方接口作为确定性执行层，以 `.eprj3` 工程、BOM、规则报告、仿真结果和制造文件作为真实交付物，避免只生成文本建议或无法编辑的静态结果。

两个月内，项目将优先打通 "**需求基线 — 原理图 — PCB — 规则检查 — 制造输出**" 的最小闭环，并以一块包含 MCU、电源、通信和传感器接口的 **4 层控制板**作为主验证工程；6 层板、关键链路自动仿真、固件骨架和实物测试作为进阶探索目标。



## 题目难度设计：A < B < C < D
A:
1.设计并实现一款锂电池供电的555呼吸灯板：配备Type-C充电接口及充电管理电路，Type-C接口仅作为5V充电输入；板载电源开关，充电时具备充电中/充满状态指示的红绿LED；使用555定时器产生PWM信号驱动10只LED实现呼吸灯效果，LED采用并联或分组并联并分别限流，亮度变化平滑，无明显闪烁；具备电池过放保护和输出短路保护，电池电压低于约3.5V时自动关断LED，并通过led指示低电量。性能要求：充电电流约0.5A并具备过充保护；电路工作稳定，充电指示明确，以保证灯板在电池欠压、输出短路等异常工况下不损坏。

B:
设计并实现一款基于MCU控制与OLED电量显示的心形氛围灯板：采用5V供电，配备Type-C供电接口；具备按键可以完成rgb灯的模式切换、颜色调节和亮度调节，模式包括常亮、呼吸、闪烁和彩虹渐变，颜色可在红、绿、蓝、黄、青、紫、白等颜色间循环，亮度设置10档可调；配备0.96英寸I2C OLED显示屏，当前工作模式、亮度档位。性能要求：模式切换响应时间不大于0.1s，呼吸和渐变效果平滑无明显闪烁，控制的rgb灯珠不少于30颗组成的心形图案。

C:
题目一　降压型直流电源
设计并实现一款降压型直流电源：输入电压范围为 11.1-12.6V，输出电压可在 3.3～5V 之间通过按键调节，额定输出电流为 2A；模块配备 OLED 显示屏，可以显示输出电压、输出电流，并可通过按键完成输出电压设定。性能要求峰值效率不低于 85%，输出纹波不大于 30mVpp；同时具备过流、过压、短路及过温保护功能，以保证模块在异常工况下可靠运行。

题目二　升压型直流电源
设计并实现一款升压型直流电源：输入电压范围为 11.1-12.6V，输出电压可在 15～24V 之间通过按键调节，额定输出功率不低于 24W；模块配备 OLED 显示屏，可以显示输出电压、输出电流、输入电压与效率，并可通过按键完成输出电压设定与限流设定。性能要求峰值效率不低于 85%，输出纹波不大于 50mVpp；同时具备过流、过压、短路及过温保护功能，以保证在异常工况下可靠运行。

D:
题目三　升降压型直流电源
设计并实现一款升降压型直流电源：输入电压范围为11.1-12.6V，输出电压可在 3.3～24V 之间通过按键调节，额定输出功率不低于 24W，并要求在输入电压低于输出设定值时工作于升压状态、高于设定值时工作于降压状态；模块配备 OLED 显示屏，可以显示输出电压、输出电流、输入电压与当前工作模式，并可通过按键完成输出电压设定、限流设定。性能要求峰值效率不低于 80%，输出纹波不大于 50mVpp；同时具备过流、过压、短路及过温保护功能，以保证在异常工况下可靠运行。

题目四　恒温加热控制模块
设计并实现一款恒温加热控制台（6*6cm）：输入电压为11.1-12.6V，驱动加热片负载功率不超过24W；控温范围15～100℃，设定温度可在30～80℃之间通过旋钮调节，控温精度优于±0.5℃，稳态温度波动不大于±0.5℃；模块配备OLED显示屏，显示当前温度、设定温度、加热占空比与工作电流，并可通过按键完成温度设定、启停控制与显示切换。性能要求加热驱动效率不低于85%，具备过流、超温、传感器开路/短路及短路保护功能，以保证模块在异常工况下可靠运行。






## 传统的PCB工程设计路线：








## 0. 一句话

五段（01 需求 → 02 调研 → 03 参考 → 04 设计 → 05 工程与交付）× 两模式；状态只认 `task-state.json`；最终交付只认 `06_project`；**H4 是唯一写入授权点**。v4.1 按策略增加工程身份证据（05.1 `eda.py project create|verify`）、页绑定图幅（05.1 `eda.py page info` + `page_profile.py resolve`）、确定性布局与断点恢复（05.2 `layout_generate.py --dry-run` → `build_batch.py plan --layout` → `resume --write-plan`）、可读性/决策/条件仿真审批（04/H4/H5）与 token 计量（05.4）。v4.2 判据硬化：模板语法/契约门（E01/E02）、坐标碰撞预检（E03）、身份等价（E06）、拒绝留痕（E07）、验收范围声明（E09）、SKILL 取章门（E10）。v4.3 证据机械化：第二网表源（E11）、引脚分类（E12）、工程归属戳（E13）、画布指纹漂移门（E14）、补偿账本（E15）、API 漂移门（E16）、案例考卷（E17）。v4.1 能力为**离线实现，真机待首跑**；v4.2/v4.3 判据已入回归门（`regress.py --offline-only` 全绿，真机门 SKIP 不冒充）。

## 1. 产物


## 2. 标准目录骨架

```text
# 说明：部分文件名按命令/任务约定；下面每条都写“产生时机 + 作用”。

```


## 3. 逐阶段产物

| 阶段 | 新增产物 | 人工门 | 说明 |
|---|---|---|---|
| 初始化 | `01–06` 空目录、`00_workspace/<taskId>/{build,delivery}`、`task-state.json`、`manifest.json` | 无 | **不生成阶段正文**；`project.json` 不写 |
| 01 需求 | `requirement.md`、`requirement.json` | **H1** | H1 后生成 `requirement-lock.json` |
| 02 调研 | `research-decision.json`；none 加 `research-skip.json`；light/deep 加计划/来源/报告 | 无 | 当前无用户确认点（见 A1） |
| 03 参考 | `reference-eval.json`、`reference-notes.md`；按需 `refs/` | **H2R**（条件） | 只有外部获取/登录/许可不明才触发 |
| 04 设计 | `design/pages/modules/netlist/bom/trace/feasibility`；v4.1 可选 `feasibility/readability_report.json`（design-dry-run）、`simulation.json`（条件仿真） | **H2 → H3 → H4** | H2/H3 不授权施工；H4 后出 `approval.md` + `design-lock.json`。v4.1 策略下 `decisionReview=v1` 需 H2 绑定调研/参考证据哈希，`readabilityPolicy=v1` 需 H4 收 design-dry-run 报告（离线实现，真机待首跑） |
| 05.1 绑定 | `project.json`、`build/baseline/`、`build/geometry/`；v4.1 可选 `build/baseline/project-verify.json`、`build/layout/*` | 无 | 只有 H4 锁有效 + preflight 全绿才建/改工程。v4.1：`eda.py project create|verify` 取工程归属证据，`eda.py page info` + `page_profile.py resolve` 固化页图幅（离线实现，真机待首跑）。v4.3：`stage_state.py --stamp-identity` 打工程/页归属戳（E13） |
| 05.2 批次施工 | `build/batches/ledger.json`、`B00x.plan.json`；v4.1 可选 `build/layout/layout-plan.json` | 无 | 逐批 apply/回读；unknown 先回读。v4.1：`layout_generate.py --dry-run` → `build_batch.py plan --layout` → apply/verify，失败用 `resume --write-plan` 只写剩余动作；ledger 增 `actionCursor`/`actionReceipts`（离线实现，真机待首跑）。v4.3：E13 归属门（planId 含 pageUuid，认不准拒干）+ E15 补偿账本（unknown 后每次补救记账，补偿失败即 blocked） |
| 05.3 全局校验 | `build/evidence/*`；v4.1 可选 actual-canvas 可读性报告 | 无 | diff/DRC/layout/modules/labels。v4.1：`layout_verify.py --scope actual-canvas` 出 H5 用可读性证据（离线实现，真机待首跑）。v4.3：`layout_verify.py --fingerprint` 画布指纹漂移复核（E14） |
| 05.4 交付 | `delivery/export/`（snapshot）、`05_审核/终验报告.md`、`06_project/...`；v4.1 可选 `delivery/report/token_report.json` | **H5** | 保存后导出；最终包只进 `06_project`。v4.1：`measure.py` 记录命令/工具事件，`token_report.py` 汇总 token（离线实现，真机待首跑） |

## 4. 关键文件职责

| 文件 | 职责 | 不该写什么 |
|---|---|---|

## 5. 五道人工门

| 门 | 审什么 | 是否授权写入 |
|---|---|---|
| H1 | 需求、约束、nonGoals、验收 | 否 |
| H2R | 外部参考获取、登录、许可 | 仅授权参考获取 |
| H2 | 页数、功能域、图幅、覆盖 | 否 |
| H3 | 块成员、框、portSide、布局意图 | 否 |
| H4 | 最终需求/页/块/网表/选型/体检/风险、破坏性清单、四要素 | **是，唯一写入点** |
| H5 | 当前 exports + save 的 delivery_hash、终验报告 | 交付验收，不替代 H4 |

## 6. 两种模式

| 维度 | 模式一：新建 | 模式二：改造 |
|---|---|---|
| 起点 | 需求/参考 | 已交付工程 + changes |
| 设计 | 从零网表 | 基线 + 变更清单 |
| 判据 | diff = 0 | diff = 预期差集；未涉及页零变化 |
| 布局 | 按模块整页 | 最小改动，不重摆无关件 |
| 基线 | `post-create` | `pre-task` |
| 交付 | 首版 | 版本化新包，旧包标 `pre-<变更>` |

## 7. 条件产物

- **模式二**：多 `04_设计/<taskId>/changes.json`；基线用 `pre-task`。
- **DONE_UNSAVED**：没有 `06_project` 的 saved-export，不能把 snapshot 当最终交付。
- **H2R**：只有外部获取/登录/许可不明时才产生 `refs/` 和获取记录。
- **仿真（v4.1 条件策略）**：v4.0 标准**没有**仿真阶段；v4.1 以 `simulationPolicy=conditional-v1` 可选启用 04.0 条件仿真，报告写 `04_设计/<taskId>/simulation.json`，由用户完成 S1，不新增第六段。缺省未启用的任务仍按 v4.0 处理（离线实现，真机待首跑）。
- **旧布局**：`phased` / `legacy` 只做兼容复核，不迁移。
- **归属戳（v4.3）**：新任务 05.1 打工程/页归属戳（`--stamp-identity`）；旧任务不受影响。

## 8. 从零执行顺序

1. `init_project.py --slug <slug> --mode new --task-id <taskId>`：只建骨架。
2. 01 写需求 → H1 → `requirement-lock.json`。
3. 02 写调研决策；none 写 skip，light/deep 写计划/来源/报告。
4. 03 写参考评估；需要外部获取时停 H2R。
5. 04.1 写页方案 → H2。
6. 04.2 写模块 → H3。
7. 04.3 写网表/BOM/trace/体检。
8. H4 → `design-lock.json`（v4.1 启用 `readabilityPolicy=v1` 时，先出 design-dry-run 可读性报告并随 `--readability` 审批；启用条件仿真时先完成 04.0 `simulation.json` 与 S1）。
9. 05.1 绑定工程 → 回读 UUID → 写 `project.json` → 基线。
10. v4.1 可选：`eda.py project create|verify` 取 `project-verify.json`；`eda.py page info` → `page_profile.py resolve` 固化页图幅；v4.3：`stage_state.py --stamp-identity` 打归属戳（离线实现，真机待首跑）。
11. v4.1 可选布局：`layout_generate.py --dry-run` 出 `layout-plan.json` 与 design-dry-run 报告 → H4 → `build_batch.py plan --layout` → apply/verify；失败 `resume --write-plan` 只写剩余动作（离线实现，真机待首跑）。
12. 05.2 批次账本 → preflight（v4.3 F6 指纹门：传基线时比画布指纹）→ apply → 回读 → verify；unknown 先回读，补救按 E15 账本记账。
13. 05.3 全局 diff/DRC/layout/modules/labels；v4.1 启用可读性策略时补 `layout_verify.py --scope actual-canvas`；v4.3 补 `--fingerprint` 漂移复核（离线实现，真机待首跑）。
14. 05.4 BOM → 保存 → 保存后导出 → 终验报告 → H5 → closeout；v4.1 可选 `measure.py` / `token_report.py` 出 `token_report.json`；v4.3 可选 `inventory_api.py --diff` API 漂移门（反射须真机）（离线实现，真机待首跑）。
15. 最终包只放 `06_project/<日期>_<状态>/`。

