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