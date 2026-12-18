# F-23 adapter.build 的 JSON 契约与 build.js 文本输出不符（建成了却判失败）

## 现象
桥接恢复后重跑，工程**实际已建成**：
`created wishforge-buck-boost at ...\_engine\04-eda\01-board`，
build-report.json 落盘、ERC 0 err、audit netcheck match 298 脚。
但引擎仍判失败：
`RuntimeError: build.js 无 JSON 输出: created wishforge-buck-boost at ... schematic: 104 parts ...`

## 复现命令
```
python -c "from wishwright.eda.adapter import RealAdapter; RealAdapter(r'...\_engine').build(r'...\board.recipe-geom.json', r'...\04-eda\01-board')"
# → RuntimeError；同时目标目录里 .eprj3 + sch/ + pcb/ + build-report 都在
```

## 根因
`RealAdapter._node()` 假设子进程 stdout 里必有一段 JSON（`txt.find("{")`，
找不到就抛"无 JSON 输出"）。`build.js` 成功路径打的是人读摘要（created / schematic: / ERC: …），
机器可读结果只写进 `--report` 指定的文件。解析契约与真实输出格式不一致。
对比：`eda.js netlist` / `eda.js sch-drc` 确实回 JSON，所以只有 build 这一路踩坑。

## 影响面
任何用到 `RealAdapter.build()` 的 P5/P6 都会"假失败"，且失败点是异常信息而不是可读状态；
重试会把已建好的工程反复 `--force` 重刷，浪费真机时间，也会掩盖真正的构建问题。

## 本轮处置
不修引擎，改用 `_node("build.js", [...--report ...])` 旁路，以 **build-report.json** 为准取证；
P5 结果里如实写"引擎判失败、工程实际建成"。第二轮落点：`_node` 增 `json_required=False` 通道，
build 以 report 文件为结构化回执（缺失才判失败），回归用假 build 输出文本 + report 文件先红。