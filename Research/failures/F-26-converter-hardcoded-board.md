# F-26 转换层硬编码单一板卡，几何复用无守卫

## 现象
`scaffold/design_to_build.py` 的 `SHEETS` 是写死的 104 个位号（U1=SC8815、U2=STM32、U3/U4=INA226、U5=TPS54202），
`notes` 写死"SC8815 四开关升降压…"，`board` 写死 3543×2953mil / 4 层。
换任何一个器件、加一个测试点、把 U5 换成别的 LDO，转换直接 `SystemExit("分页与器件表不一致")`。
几何（sch/pcb）同样只能复用上一轮的 `board.recipe-geom.json`，而引擎没有任何"这套几何还配不配这个设计"的检查。

## 复现命令
```
# 从 design.json 删掉一个器件（如 TP5）后转换
python EDA_Agent/src/wishwright/scaffold/design_to_build.py design.json out.json
# → SystemExit: 分页与器件表不一致: ['TP5']
```

## 根因
转换层是按"这一块板"写的，不是按"设计"写的：分页表、注释、板框尺寸都是常量。
几何复用又只比文件名不比内容，器件集合/封装/引脚一变，旧坐标会静默错位——比报错更危险。

## 影响面
本轮之所以能过，是因为探针同源、架构未变，设计数据与上一轮逐字节同构（改的只有 ID 与版本字段）。
一旦进入改版（P8）或换料，转换层就是第一道断点；几何错配则可能一路错到读回才发现。

## 本轮处置
本轮沿用，但用脚本加了两道自建守卫：`design.devices` 与 `recipe.parts` 集合必须全等才允许复用几何；
配方落盘时保留来源声明。第二轮落点：分页表由 `design.architecture.modules` + 前缀规则推导（常量只剩符号/封装库），
板框从 `board_size_recommendation` 取；`geometry_guard()` 校验器件集+封装+引脚数三重一致，回归用例覆盖"少一个器件"先红。