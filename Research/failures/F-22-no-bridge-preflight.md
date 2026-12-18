# F-22 真机前置无桥接预检，客户端掉线在 build 才爆

## 现象
`RealAdapter.build()` 直接起 `node build.js`，5.5 秒后抛
`RuntimeError: build.js 无 JSON 输出: Error: resolving system-library device(s) needs the LCEDA/EasyEDA Pro CLI ... the EDA client is not running`。
此时 `lceda-pro doctor` 早已能查出 `connected:false`——但没有任何一步在派工前看它。

## 复现命令
```
lceda-pro doctor                 # {"ok":true,"value":{...,"connected":false,...}}
python -c "from wishwright.eda.adapter import RealAdapter; RealAdapter(r'...\_engine').build(recipe, out)"
# → 5s 后 RuntimeError，工程未建
```
（客户端进程还在，但桥接窗口被关：`session list` 返回 []）

## 根因
`close_stale_sessions()` 里已经把 `session list` 的异常静默吞掉（CLI 不可达返回 []），
RealAdapter 其余入口没有 doctor/connected 探针；build/netlist/sch_drc 都在"以为客户端在"的前提下发出。

## 影响面
每个 P5/P6/P7 工作包都要先烧一次失败才能发现环境问题；耗时 5–60s 不等，且错误信息埋在
stdout 文本里，容易被误判成"配方错/库查不到"。

## 本轮处置
手工 `lceda-pro activate` 唤醒服务窗口后重跑（bridgeVersion 4.1.123，versionMatch true）。
第二轮落点：`RealAdapter` 增 `preflight()`（doctor connected + versionMatch + 目标路径会话清点），
build/netlist/sch_drc 入口先过 preflight，失败即 `blocked` 且理由含 doctor 原文；回归用假 CLI 桩先红。