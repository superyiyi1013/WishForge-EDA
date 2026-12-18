# F-16-autoroute-server-shutdown

- 现象：eda.js route（阻塞式 autoRouting）invoke 返回 SERVER_SHUTTING_DOWN；随后 doctor CLI_NOT_CONNECTED，主客户端进程消失；首次调用还因工具超时留下孤儿 headless 会话。
- 根因：阻塞式 autoRouting 长任务期间客户端服务退出（崩溃或被关闭），invoke 无 job 观测面；工具层超时杀 driver 不杀 headless 客户端。
- 修复：改用 startAutoRouting+getAutoJobStatus job 模型轮询（技能 Troubleshooting 官方建议）；客户端缺失时按技能用 CLI open --headless 恢复；孤儿会话先核验再清理；长任务一律后台+轮询。
- 证据：p6-probe-job.js 探针确认 startAutoRouting/getAutoJobStatus 存在；p6-route-job.js 后台执行中。
- 日期：2026-12-18
- 状态：fix-in-progress（布线结果待验）
