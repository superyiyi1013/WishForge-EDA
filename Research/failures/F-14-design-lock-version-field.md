# F-14-design-lock-version-field

- 现象：gate H4 输出 design_version:1 与修订 v2 不符
- 根因：锁版本取 design.json 的 version 字段，修订链漏改字段即停摆
- 修复：锁版本=单调合并计数（内容 hash 变即递增），文件 version 仅作下限；同内容重并不递增
- 证据：重过 H4 得 design_version:2；回归覆盖递增/不递增两态
- 日期：2026-12-18
- 状态：fixed（回归/真机实证见证据）
