# TRAE 转接头（技能源码的一部分，随本体一起维护；不是 build/assemble.py 的生成物）
# 本体见 03_skills/domain/power/buck-digital-loop/SKILL.md
# 区分：EDA_Agent/hosts/ 才是装配线生成物（勿手改）；技能内 hosts/ 是平台转接头源码。

paths:
  - "EDA_Agent/03_skills/domain/power/buck-digital-loop/**"
  - "Output/*/baseline/design/**"

加载时机：派活才起（hardware-design / system-design 工作包命中 Buck 域时）。
常驻硬约束见 AGENTS.md，不在此重复。