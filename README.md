# WishForge-EDA · 愿造

**用最贵的方式做成，不算做成。**

`AI Agent 赛道` · `基线模型：DeepSeek V4.1 Flash 1017` · `#嘉立创EDA AI生态热身赛`

---

## 一、为什么做这件事

AI 已经能画 PCB 了 —— 但"能画"和"用得上的那一档"不是同一件事。

**顶级闭源模型**（Claude Fable 5.2、GPT-6.2 Astra、Claude Opus 5.5、Gemini 4 Neon 等）能把简单的板做完。
代价是单任务几美元 —— 约为常用国产模型的 7 到 22 倍。

**产业级方案**更贵：迭代几百个布局、评估几千种排列，跑在超级计算机上，客户名单是 Tier 1 OEM。

**而同样的提示词交给国产模型，交付的工程压根不能用。**

> 便宜的不够用，够用的太贵，中间是空的。

## 二、这个项目要回答的问题

基线是 **DeepSeek V4.1 Flash 1017**（开源权重，MIT 协议，1M 上下文，552B MoE）。

| | 数值 | 与顶级模型的差距 |
|---|---|---|
| 综合智力 | 39.5 | 顶级模型约 52–58，**约为其 2/3–3/4** |
| 单任务成本 | $0.27 | 顶级模型 $2–6，**约为其 1/7–1/22** |

> **差的那 1/3，能不能用"做法"补回来？**

这是本项目唯一要回答的问题。
补得回来，命题成立；补不回来，这条路就该认输。

## 三、我们的假设

> **这是待验证的假设，不是已实现的结论。**

模型的智力不够，不等于它做不成。

约束、工作流、技能、角色、领域数据，可以把"它自己发挥不出来的那部分能力"接上去。
**能力本来就在，缺的是让它发挥出来的装置。**

所以本项目要做的，不是训练一个更强的模型，而是给同一颗模型造一套做法 ——
然后证明：这套做法到底让它在 PCB 设计上，从"不能用"走到了哪一步。

## 四、范围

**支持**
- 2–6 层 PCB 的完整设计：原理图 → PCB 布局布线 → BOM → Gerber / 坐标文件 → 检查报告

**不支持（并且会主动告知）**
- 射频电路与天线、阻抗敏感的射频叠层
- 高速串行接口（DDR 布线、PCIe、SerDes、>1 Gbps 差分）
- 机械结构件设计、EMC 预认证、量产级 DFT

超出范围时不硬做：说明原因、标注风险、交出人工接管的位置。

## 五、怎么算做成了

*（待填 —— 判据、验收表、对照组设计）*

计划采用三组对照：

| 对照组 | 说明什么 |
|---|---|
| 1017 裸跑 | 基线：裸模型到哪一步 |
| 1017 + 本项目的做法 | 增益：做法补上了多少 |
| 顶级模型裸跑 | 参照：追平到哪一步 |

以及同轴消融：逐项关掉约束 / 技能 / 角色 / 数据，看增益来自哪一件。

## 六、状态

**立项中** —— 2026-12-06。

这是探索，不是成品。开发记录从第一天起连续保留。

---

## 参考

产业现状（2026）：
[Cadence AuraStack](https://www.circuit-board-design.com/blog/agentic-ai-in-pcb-design-how-cadence-aurastack-is-changing-hardware-development-in-2026-fdh0) ·
[PCB-Bench (ICLR 2026)](https://digailab.github.io/PCB-Bench) ·
[AI in PCB design: what actually works in 2026](https://adityachilka.com/writing/ai-in-pcb-design-what-actually-works.html)

模型数据：
[Artificial Analysis](https://www.linkedin.com/posts/artificial-analysis_deepseek-v41-flash-overtakes-deepseek-v4-activity-7503914824276267008-Le7K) ·
[Command Code model index](https://commandcode.ai/models/deepseek-v4-1-flash)

> 旧版项目设想（技术路线草稿）见 [docs/project-vision-v0.md](docs/project-vision-v0.md)。