# EDA_Agent · WishForge 能力源

WishForge 自身的全部可复用能力都在这里维护一份。三个世界：`EDA_Agent/`（能力）、`Output/<board>/`（一块板）、`Research/`（考核）。总规划见 [docs/00_…-codex.md](../docs/00_智能体从零跑一个PCB工程-项目规划-codex.md)。

## 布局

| 路径 | 职责 | 加载时机 |
| --- | --- | --- |
| `AGENTS.md` | ≤30 行常驻硬约束（三不/H4 唯一写入/四态诚实/静态边界） | 每次会话 |
| `tools.yaml` | 工具能力契约（官方技能/检查器/EDA 操作/脚手架），含确定性等级与验证状态 | 编排时读 |
| `01_workflows/` | `stages.yaml`（P0–P8 阶段机）、`pcb-new.yaml`、`pcb-revise.yaml` | 编排时读 |
| `02_agents/` | 10 张角色卡（职责/前置/输入输出契约/权限/技能/工具白名单） | 派活才起 |
| `03_skills/` | 官方两技能（只读引用）+ `common/` + `domain/`；`INDEX.md` 索引 | 命中才加载 |
| `schemas/` | 18 份交接契约（board/task/state/requirement/scheme/design/work_package/verification/build_plan/layout/result/final_report/impact/…），数组元素结构、数值下限、必需覆盖均有硬校验 | 校验时 |
| `src/wishwright/` | 运行时：`runtime`(init/state/dispatch/budget/watchdog/workflows 单源)、`artifacts`(store 原子写)、`checks`(contract/gates/id_chain/design_check/impact)、`scaffold`(buck 确定性计算)、`eda`(静态适配) | 执行 |
| `build/` | `hosts.json` 平台矩阵 + `assemble.py` 装配线 + `populate_demo_board.py` | 加平台/演示 |
| `hosts/` | 生成物（trae/qoder/dsh/doubao/workbuddy 骨架），勿手改 | 部署到目标板 |
| `briefs/` | B 级宿主开场任务书 | 每次会话贴 |
| `tests/` | 93 项离线回归 + `fixtures/`（Buck 完整/仅显示/缺证据/保护缺项/验证签认等反例） | 回归 |
| `知识库/bricks/` | 经验证参考电路（待实际验证后沉淀，不预置） | 命中才加载 |
| `docs/devlog/` | 开发记录（连续保留） | — |
| `rules/ templates/ contexts/ hooks/ .wishwright/` | 占位，按需启用（见总规划 §9.5） | — |

## 官方技能（上游克隆，只读，不改不执行）
- `03_skills/easyeda-cli-skill`：CLI 驱动客户端（detect/Source API/导出/doc）。需真机，静态期禁用。
- `03_skills/easyeda-eprj3-skill`：离线 .eprj3 构造/校验（build/netlist/drc/recipe）。属 EDA 施工与验证，静态期禁用。
- 二者作为二期真机/离线工程执行器入口，经 `src/wishwright/eda/adapter.py` 接入并过 H4+身份门后启用。

## 离线运行（零第三方依赖，零付费，不跑 EDA/仿真）

仓库根目录执行：

```bash
python EDA_Agent/wf.py selftest          # 93 项离线回归
python EDA_Agent/wf.py demo              # Buck 三路分流 + 断点恢复演示
python EDA_Agent/build/assemble.py       # 生成 hosts/ 宿主骨架（生成物勿手改，漂移有回归拦截）
python EDA_Agent/build/populate_demo_board.py   # 填充 Output/buck-digital-loop 演示板

# 工程组织 CLI（信封分账：板级 BOM 成本与模型调用成本两本账）
python EDA_Agent/wf.py init --slug <board> --auto --envelope '{"board_cost_cap_cny":50,"model_cost_cap_cny":2,"max_layers":4,"destructive_allowed":false,"non_goals":["射频"],"external_fetch":"ask"}'
python EDA_Agent/wf.py gate --slug <board> --gate H1 --file <requirement.json> --auto
python EDA_Agent/wf.py gate --slug <board> --gate H2R --file <request.json> --answers <answers.json>   # 改版签认，任何模式不自动豁免
python EDA_Agent/wf.py gate --slug <board> --gate H5 --file <final_report.json> --release-dir releases/<ver> --auto
python EDA_Agent/wf.py dispatch --slug <board> --stage P4 --role hardware-design --goal ... --skill domain/power/buck-digital-loop --expected design --requirement-refs '["R-VIN","R-VOUT","R-IOUT","R-EFF","R-RIPPLE","R-PROT","R-UI","R-LOOP"]'
python EDA_Agent/wf.py accept --slug <board> --wp <wp_id> --result <result.json> --design <design.json> --merge-gate H4 --auto
python EDA_Agent/wf.py impact --slug <board> --changed R-VOUT D-SAMPLING   # 改版影响分析：沿 ID 链找需重算部分
python EDA_Agent/wf.py watchdog --slug <board> --timeout 900               # 超时三态评估（静态期脚本子集）
python EDA_Agent/wf.py status --slug <board>
python EDA_Agent/wf.py resume --slug <board>
```

## 静态施工边界
- `eda/adapter.py` 真机入口硬禁用（调用抛 `StaticConstructionError`）；`OfflineDouble` 只是组织回归测试替身，不写 .eprj3、不跑 DRC/仿真。
- `tests/fixtures/` 与演示板器件证据为 **fixture 占位（非真实器件）**，标 `_fixture: true`。真实设计必须官方库查表（AGENTS.md 第一条）。
- 技能/角色/契约/状态机/门/预算/装配线已可离线跑通；真机 EDA、仿真、Web 前端、多宿主实接留待二/三期。

## 纪律
一次调用只装角色卡 + 一个主技能 + 最小证据 + 当前问题；产物先提案（tasks/）后契约校验再过门合并（baseline），交互门无答复不合并；工作包必须挂需求 ID（P2–P6），方案锁版本不匹配拒派；前置不满足拒派；下游问题定向返工不整板重做；方案修订自动标记下游待重算（stale）；报告四态诚实，脚本可降级 pass 不得晋升模型自报失败。