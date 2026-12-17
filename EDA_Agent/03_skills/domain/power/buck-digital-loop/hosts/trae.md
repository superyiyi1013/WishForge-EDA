# TRAE 规则片段（由 build/assemble.py 生成，勿手改）
# 本体见 03_skills/domain/power/buck-digital-loop/SKILL.md

paths:
  - "EDA_Agent/03_skills/domain/power/buck-digital-loop/**"
  - "Output/*/baseline/design/**"

加载时机：派活才起（hardware-design / system-design 工作包命中 Buck 域时）。
常驻硬约束见 AGENTS.md，不在此重复。