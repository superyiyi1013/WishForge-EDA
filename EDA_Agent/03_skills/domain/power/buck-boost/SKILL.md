---
name: buck-boost
scope: domain/power
type: text
version: 0.1.0
loads: [system-design, hardware-design, simulation, schematic, pcb, firmware]
---

# Buck-Boost 数控电源（SC8815 放电模式）· 专业工作方法

探针 c7 升级版催生的第二个领域技能。服务方案/电路/验证/原理图/PCB/固件；一次调用只装载本技能+当前模块问题。

## 1 适用条件
输入 11.1–12.6V（3S），输出 3.3–24V 按键可调，全范围额定 ≥24W（3.3V@7.27A），峰值效率 ≥90%，纹波 ≤50mVpp，四保护。不适用于纯 Buck（用 buck-digital-loop）或 >36V 母线。

## 2 前置输入
需求锁 R-ID；方案锁 D-ID 版本匹配；器件证据官方库来源。缺方案锁拒派电路工作包。

## 3 专业知识
- SC8815 放电模式（EN_OTG=1）：VBAT=输入侧，VBUS=输出侧，真四开关同步升降压，外置 FET。
- 电压设定：VBUSREF_I_SET 寄存器，<10.24V 用 RATIO=5x（10mV 步进），>10.24V 用 12.5x（25mV 步进）；0.1V 用户步进两档均可达。
- 限流：IBUS/IBAT 寄存器动态可调，**最小 >0.3A，不可设 0**；量程 ∝ 1/Rsense（EVM 6A@10mΩ → 5mΩ 约 12A）。输出 7.27A 必须 VBUS 侧 5mΩ。
- 采样电阻共用：SC8815 自身限流采样与 INA226 共用同一电阻，Kelvin 接法，两路读数交叉校验。
- 内置 10bit ADC 分辨率粗（~35mV/LSB@36V 量程），显示与保护阈值用外置 INA226（16bit）。
- 保护双层：芯片内部（限流 hiccup/OVP/短路/TSD）+ MCU 监督（INA226/NTC → /CE 关断）。每项写检测-关断-恢复。
- 辅助电源必须输入侧独立取电：输出设定 3.3V 时输出侧取电会跌落。
- 充放电控制器用作通用电源的坑：充电模式默认使能需 PSTOP/CE 处理；ACIN 检测脚不用时按应用笔记处理；VDRV 不用电荷泵时短接 VCC；INT 上拉 100k，I2C 上拉 4.7k。

## 4 确定性计算与仿真（脚本承担，模型不手算）
入口 `src/wishwright/scaffold/buck_boost.py`（available，零依赖，非法输入抛错）：
- `loss_breakdown`：导通/DCR/采样/开关/栅驱/死区/磁芯/静态八分项 + 效率（boost 输入电流效率迭代）。
- `ripple_estimate`：buck ΔI·ESR+ΔI/(8fC)；boost Iout·D/(fC)+ESR·I_peak（保守上界）。
- `thermal_estimate`：集中参数温升（非热仿真），对照 NTC 阈值。
- `simulate_steady`：理想开关固定占空比稳态仿真（欧拉），交叉验证纹波/效率；**不含厂商环路模型，闭环稳定性不得据此断言**。
- 默认寄生参数是占位估算，真实 BOM 落定必须显式传参重算。

## 5 工具能力
library_resolve 真机官方库查引脚/封装（available，4.1.123 实测）；scaffold/buck_boost 计算+稳态仿真（available）；design_check/id_chain（available）；netlist 比对/DRC 真机（available，eprj3 脚本）。

## 6 决策方法
候选按 datasheet 级证据取舍，不凭直觉：集成 FET 方案先查输出电压上限（TPS55288 系 22V 陷阱，见 Research/failures F-01）；I2C 数字设定优先于 PWM 模拟设定（步进精度/噪声）；外置 FET 换电流与热裕量。

## 7 失败处理
- 输出电压上限/限流量程/最小限流不满足 → 换器件或改采样电阻，重算量程，不硬凑。
- 寄存器/引脚凭记忆 → 停下查 datasheet 引脚表与寄存器表，查不到报错。
- 仿真与计算偏差 >10% → 查寄生参数与积分步长，不直接采信任一方。

## 8 经验案例与参考警戒
- F-01：TPS55288/TPS552882 LCSC 参数与 TI datasheet 均标输出 0.8–22V、OVP 22.5–24.5V；"集成 FET+I2C 最简"直觉在 24V 需求下直接失效。选型第一道闸是参数表，不是封装/价格。
- SC8815 是充电控制器：放电模式寄存器配置与充电默认态不同，照抄充电参考设计会默认开启充电。
- 输出电容 DC-bias 降容：50V 22µF X5R 在 24V 下有效容量约减半，纹波计算必须用降容后值。

## 9 验收方法
- 控制链五问完整到达执行器（SC8815 I2C 寄存器→功率级→INA226 再采样）。
- 保护矩阵 4×3 逐项可溯源；/CE 关断路径落到具体网络。
- 效率/纹波按计算+稳态仿真双证据，偏差与口径如实报告；实物测量待打样，未测直说。

## ID 链示例
R-POUT → D-TOPOLOGY → 预期网络(VBUS/功率级) → 施工批次 → 网表读回 → 损耗/纹波复算。改采样电阻时沿链重算限流量程与效率。