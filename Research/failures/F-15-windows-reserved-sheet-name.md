# F-15-windows-reserved-sheet-name

- 现象：git add/hash-object 对 sch/Schematic1/aux.esch2 报 ENOENT，.NET/cmd 可见可读；整目录 add 失败。
- 根因：AUX 是 Windows 保留设备名，aux.esch2 被 Win32 CreateFile 解析为设备路径；客户端 libuv 用 \\?\ 前缀绕过故可写，git/资源管理器不行。
- 修复：页名 AUX→AUXPWR；转换层加 WIN_RESERVED 防御检查；红版经 libuv cpSync 归档 04-eda/03-archive-red-v1 后 force 重建。
- 证据：重建后 auxpwr.esch2 存在、门禁全绿、客户端网表零差 298/298；git add 通过。
- 日期：2026-12-18
- 状态：fixed
