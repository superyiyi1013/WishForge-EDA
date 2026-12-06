# WishForge-EDA · 愿造

**面向嘉立创 EDA 的低成本、可验证、许愿式硬件开发智能体**

> 用最贵的模型和大量重试换一块简单PCB板，不算可复制的工程能力。

`研究中` · `基线：DeepSeek V4.1 Flash 1017` · `范围：2–6 层 PCB` · `#嘉立创EDA AI生态热身赛`

---

## 这是什么

你描述一个愿望——"一个能测室内温湿度、电池供电、手机上能看的装置"——
WishForge-EDA 想把它走成一份可制造的设计：需求基线、方案、选型、原理图、PCB、规则检查、制造文件。

目前还在研究阶段：文档与目录骨架先行，代码尚未开始。

## 要回答的问题

AI 已经能画 PCB 了，但"能画"和"用得上的那一档"之间隔着一整个成本台阶。

| 名次 | 模型 | AIHOT 评分 | 输入（¥/百万 token） | 输出（¥/百万 token） | 输入相对 1017 |
|---|---|---|---|---|---|
| 1 | Claude Fable 5.2 | 79.8 | 53.36 | 266.82 | 53× |
| 2 | Gemini 4 Neon | 78.2 | 20.01 | 100.06 | 20× |
| 3 | Gemini 4 Carbon | 77.0 | 26.68 | 133.41 | 27× |
| 4 | Claude Opus 5.5 | 75.6 | 26.68 | 133.41 | 27× |
| 5 | GPT-6.2 Astra | 75.0 | 53.36 | 266.82 | 53× |
| 7 | GPT-6.2 Sol | 73.7 | 13.34 | 66.71 | 13× |
| 8 | Gemini 4 Hydrogen | 73.5 | 10.01 | 50.03 | 10× |
| **23** | **DeepSeek V4.1 Flash 1017（本项目基线）** | **65.9** | **1** | **4** | **1×** |

> 榜首 79.8 分，1017 拿 65.9 分——差的那 1/6，能不能用"做法"补回来？
> 代价是 1/53 的输入价格。

**这是本项目唯一要回答的问题。**

## 打算怎么做

> 📐 以下是设想，尚未实现。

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

`EDA_Agent/skills/` 按这些环节预留了 `s0`–`s7`，目前是空位。
链路成不成立，取决于这八段能不能真跑通——在跑通之前，它只是假设。

## 怎么算做成了

| 对照组 | 说明什么 |
|---|---|
| 1017 裸跑 | 基线：裸模型到哪一步 |
| 1017 + 本项目做法 | 增益：做法补上了多少 |
| 顶级模型裸跑 | 参照：追平到哪一步 |

外加同轴消融：逐项关掉约束 / 技能 / 角色 / 数据，看增益来自哪一件。
判据与验收表还在制定，不预支结论。

## 范围

**做**：2–6 层 PCB 的完整设计——原理图 → 布局布线 → BOM → Gerber → 检查报告

**不做，并会主动告知**：射频与天线、高速串行（DDR / PCIe / SerDes / >1 Gbps 差分）、
机械结构件、EMC 预认证、量产级 DFT。
超出范围不硬做：说明原因、标注风险、交出需要人工接管的位置。

## 状态

**研究中** —— 2026-12-06 立项，周期约 2 个月。

这是探索，不是成品。**不预支结论。**

## 文档

- [立项探索版 v0.1](docs/proposal-v0.1.md) —— 完整论证、范围与验证方案
- [历史草稿 v0](docs/project-vision-v0.md) —— 早期技术路线设想，已被 v0.1 取代
- [开发记录](EDA_Agent/docs/devlog) —— 从第一天起连续保留

## 许可

[MIT](LICENSE)

## 参考

产业现状：[PCB-Bench (ICLR 2026)](https://digailab.github.io/PCB-Bench) ·
[AI in PCB design: what actually works](https://adityachilka.com/writing/ai-in-pcb-design-what-actually-works.html)

模型数据：[Artificial Analysis](https://www.linkedin.com/posts/artificial-analysis_deepseek-v41-flash-overtakes-deepseek-v4-activity-7503914824276267008-Le7K) ·
[Command Code model index](https://commandcode.ai/models/deepseek-v4-1-flash)
