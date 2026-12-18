# F-07 编号布局迁移：单源+迁移+回归三件套

- 日期：2026-12-18
- 阶段：引擎进化（用户硬约束：产出目录树根级与子目录都要顺序前缀编号）
- 严重度：中（迁移过程暴露三类缺陷，均已红→绿）

## 变更

新增 `src/wishwright/layout.py` 作编号布局唯一真相源：
00-board.json / 01-baseline{01-requirement,02-decisions,03-scheme,04-design} /
02-evidence{01-refs,02-research} / 03-tasks/<task>{00-task,00-state,01-stages/01-P1…08-P8,
02-build,03-review,04-journal} / 04-eda / 05-delivery{01-releases,02-firmware,03-report} / 06-revision。
引擎 10 模块字面量全部改走 layout；测试 6 文件同步；活板经 migrate_layout.py 迁移
（目录重命名+JSON 内相对路径重写+元数据脱题库）。

## 迁移中暴露并修复的缺陷

1. **替换二次匹配**：STR_MAP 的兜底项 `stages/` 会命中已重写的 `01-stages/`，产生 `01-01-stages`。
   修复：删除兜底项（阶段名枚举已全覆盖）；活板 8 个 JSON 二次修复。
   教训：字符串重写表必须保证"替换结果不再被后续规则命中"，或单_pass_最长匹配。
2. **引擎漏改级联**：gates.h5/dispatch/budget 仍写旧 board.json/journal 路径，
   selftest 54 错误全由 helper 级联放大。修复：grep 全量清零旧字面量（含 journal/build/review）。
   教训：布局重构的完成定义是"grep 旧字面量=0 且回归绿"，不是"主流程能跑"。
3. **回归入口误记**：本机 python 无 pytest，真实入口是 `wf.py selftest`（unittest）。
   教训：环境事实（解释器/包/入口）必须实测记录，不凭记忆。

## 回归

selftest 99 项：迁移后首跑 54 错误→修引擎漏改→1 失败（budget 账本路径）→修→**99 全绿**。
活板 wf.py status 核验：stage=P5、7 工作包路径均为编号新路径、P5-07 pending。