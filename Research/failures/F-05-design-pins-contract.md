# F-05 · 设计契约引脚表不一致 + 轻触按键同侧引脚陷阱 + 结案语义

- **发现**：2026-12-18，P4 首次 H4 验收。
- **缺陷 a（契约不一致）**：design.schema.json 中 `devices[].pins` 为可选字段，但 id_chain 校验要求网表引用的每个引脚必须存在于器件 pins 表——省略 pins 导致 50 网络全部"引脚不存在"红。schema 与 check 的必填语义必须对齐。
- **缺陷 b（物理陷阱）**：四脚轻触按键 1/2 为同侧端子、3/4 为同侧端子；网表若用 1+2 作开关两端会把同一节点短接。必须 1+3（或 1+4）。
- **缺陷 c（运行时语义陷阱）**：accept 即使 design_check=return_upstream 也会把 work package 结案（accepted:true）；晚到修订必须派新工作包，不能复用已结案 wp。语义本身正确（防晚到结果污染），但代理流程须预知。
- **修复**：新建 scaffold/design_pins.py（引脚补全工具：IC 按官方引脚表、通用件按封装规则、按键 1+2→1+3 自动修正）；104 器件补全、4 处按键修正；P4-06 新工作包重提 H4。
- **进化归属**：design.schema.json 应将 pins 设为必填（或 id_chain 显式声明依赖）；buck-boost/eprj3 技能增补按键引脚对规则与"结案后修订走新 wp"流程注记。
- **验证**：design_pins.py 输出 devices_filled=104 / switch_pins_fixed=4；P4-06 H4 合并结果见 devlog。