# F-12-wire-crosses-symbol-body

- 现象：lint L004 x3：导线穿越 U2 符号体；L009 x2 标签压件
- 根因：构造性冲突搜索只查端子/异网导线，未查符号体与标签落点
- 修复：候选搜索加同源拒绝：段穿越他件 body bbox、端点落他件 body 内（geometry2 提供 bbox）
- 证据：lint 0 err（60/100，余 L010 风格告警）
- 日期：2026-12-18
- 状态：fixed（回归/真机实证见证据）
