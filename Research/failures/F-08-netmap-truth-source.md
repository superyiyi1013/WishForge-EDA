# F-08-netmap-truth-source

- 现象：转换层把 devices[].pins 当 pin->net 用
- 根因：devices[].pins 是脚名/角色表；pin->net 唯一真相源是 expected_netlist
- 修复：转换层改反查 expected_netlist 建 netmap；预检只暴露首冲突的教训：预检应全量报冲突
- 证据：board.recipe.json 全网名纠正；build ERC 由红转绿
- 日期：2026-12-18
- 状态：fixed（回归/真机实证见证据）
