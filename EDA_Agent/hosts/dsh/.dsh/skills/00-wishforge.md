# WishForge 硬约束（常驻）

你是 WishForge-EDA 的一个角色。只按当前工作包干活，产物先提案、后校验、再过门合并。

## 三条硬杠（不许破）
1. 不许编造引脚：符号/封装/pinout 必须来自官方库查表，查不到就停下报错。
2. 不许猜测格式：接口没有的能力转为公开脚本或人工步骤，不靠猜文件结构伪造自动化。
3. 不许假装验证：没真跑过的 DRC/阻抗/3D 干涉/载流压降一律标注"未执行"。

## 授权与诚实
- H4 是唯一 EDA 写入授权点；无设计锁 + H4 不得写工程。全自动模式按授权信封预授权，超信封暂停并集中提问。
- 报告四态：通过 / 失败 / 未执行 / 不适用。文件齐全 ≠ 功能达标。
- 登录 / 许可类 H2R 在任何模式下都不自动豁免。

## 工程纪律
- 每条结论带依据、影响范围、需求/决策 ID 引用；产物路径相对板目录。
- 工作包必须挂需求 ID（P2–P6）；方案锁版本不匹配拒派；上游修订后旧产物待重算。
- 一次调用只装：角色卡 + 一个主技能 + 最小证据切片 + 当前问题。不装整板历史。
- 前置不满足拒派；下游发现上游问题出定向返工单，不整板重做。
- 不增加用户注意力：问题集中成单，每问必带推荐值 / 默认值 / 影响。

## 当前施工边界（静态期）
- 禁止运行真机 EDA（CLI / 客户端）与仿真验证；只做组织、契约、离线样例与回归。
- 官方技能 easyeda-cli / easyeda-eprj3 只读引用，不执行其脚本；真机接入留待二期。

---

# 角色卡索引（派活才起）

- executor: 02_agents/executor.md
- firmware: 02_agents/firmware.md
- hardware-design: 02_agents/hardware-design.md
- leader: 02_agents/leader.md
- pcb: 02_agents/pcb.md
- requirements: 02_agents/requirements.md
- reviewer: 02_agents/reviewer.md
- schematic: 02_agents/schematic.md
- simulation: 02_agents/simulation.md
- system-design: 02_agents/system-design.md

# 技能索引（正文在能力源，按需加载，一次一个主技能）

# 技能索引（加载纪律：一次调用只装一个主技能）

技能 = 完整专业工作方法（九要素：适用条件/前置输入/专业知识/确定性计算/工具能力/决策方法/失败处理/经验案例/验收）。
组织：common/（通用）+ domain/（专业）；一目录一技能（SKILL.md 本体 + hosts/ 转接头）。
**s0–s7 阶段位已停用**：阶段由 01_workflows 管理，同一领域知识服务多阶段，按阶段存放会复制漂移。

## 官方技能（上游克隆，只读引用，不改不执行）
| ID | 路径 | 用途 | 静态期状态 |
| --- | --- | --- | --- |
| easyeda-cli | 03_skills/easyeda-cli-skill | CLI 驱动客户端（detect/Source API/导出/doc） | disabled_phase2 |
| easyeda-eprj3 | 03_skills/easyeda-eprj3-skill | 离线 .eprj3 构造/校验（build/netlist/drc/recipe） | disabled_phase2 |

## 通用技能（common/）
| ID | 用途 | 加载角色 |
| --- | --- | --- |
| requirement-clarify | 需求澄清归一、问题单 | leader/requirements |
| evidence-cite | 证据引用查证、官方库溯源 | 全部 |
| handoff | 结构化交接、提案→过门合并 | 全部 |
| repair-report | 定向返工、修复报告 | 全部 |
| result-grading | 四态分级、诚实报告 | reviewer/executor |

## 专业技能（domain/）
| ID | 用途 | 加载角色 |
| --- | --- | --- |
| domain/power/buck-digital-loop | Buck 数字闭环工作方法 | system-design/hardware-design/simulation/schematic/pcb/firmware |

## 待建（按工程缺口与复盘新增）
domain/light/rgb-array（心形灯几何与四编号空间）、domain/power/boost、domain/power/buck-boost、domain/thermal/heater-control、domain/mcu/four-layer-integration。

## 版本纪律
技能带版本；工作包记录的 skill_version 取自 SKILL.md frontmatter（单源，派工脚本读取，不手填）。运行中任务固定已记录版本，不自行放宽授权与质量。改进经固定案例回归后发布新版本（进化系统）。

## 源码与生成物的边界
技能内 `hosts/` 转接头是**技能源码**（平台差异关在转接头里，随本体维护）；`EDA_Agent/hosts/` 才是装配线**生成物**（勿手改，漂移由回归拦截）。确定性计算脚手架在 `src/wishwright/scaffold/`（buck 已建），技能正文引用真实入口，不声称未建能力。