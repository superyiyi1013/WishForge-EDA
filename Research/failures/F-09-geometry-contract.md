# F-09-geometry-contract

- 现象：几何一次成型失败：sheetAt 缺失/短截线方向错/共线无解
- 根因：recipe 页数须数值 sheets；sheetAt 仅在 sch.place 存在时返回；预置封装旋转约定与 ic 相反；异网端子共线时直线短截线无解
- 修复：两阶段 place->geometry->wires；方向按引脚局部坐标主轴符号；加 L 形折线候选+构造性冲突搜索（判定与 build 预检同源、含页过滤）
- 证据：WIRES-PASS 104 placed/298 stubs/0 连通错误
- 日期：2026-12-18
- 状态：fixed（回归/真机实证见证据）
