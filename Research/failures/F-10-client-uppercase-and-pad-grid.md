# F-10-client-uppercase-and-pad-grid

- 现象：首次真实 build 红：E006/NET_MISMATCH x6 + D013 x36
- 根因：客户端 PCB 侧网络名大写化（INTn->INTN）；PCB 网格步距小于焊盘外延 AABB（C1210 +/-86.5mil 等）致封装重叠
- 修复：netmap 值统一 upper（映射留痕、零差按大写归一）；PCB_GRID/PCB_IC 改按焊盘外延间距重排
- 证据：重跑 ERC 0 err、DRC 100/100、netcheck OK
- 日期：2026-12-18
- 状态：fixed（回归/真机实证见证据）
