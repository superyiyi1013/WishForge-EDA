---
name: buck-boost
scope: domain/power
type: text
version: 0.3.0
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
- 充放电控制器用作通用电源的坑：充电模式默认使能需 PSTOP/CE 处理；ACIN 检测脚不用时按应用笔记处理；VDRV 不用电荷泵时短接 VCC（**栅驱=VCC=5V**，CP 悬空，datasheet 不推荐电荷泵）；INT 上拉 100k，I2C 上拉 4.7k。
- 内部 DAC 精度档：5x=3.6–10.24V、12.5x=9–24V（±2%）；3.0–3.6V 可设但精度不保，靠 MCU 对 INA226 实测闭环微调 DAC 码。COMP=10k+22nF（EVM 验证值）；栅阻 2Ω；BT1/BT2 100nF；软启 ~10ms，VBUS<1V 限流折返 1/10，带载启动需 DIS_ShortFoldBack=1 启动后回 0。
- /CE 高电平关断**同时禁用 I2C**：恢复必须先拉低再重配寄存器。

## 4 确定性计算与仿真（脚本承担，模型不手算）
入口 `src/wishwright/scaffold/buck_boost.py`（available，零依赖，非法输入抛错）：
- `loss_breakdown`：导通/DCR/采样/开关/栅驱/死区/磁芯/静态八分项 + 效率（boost 输入电流效率迭代）。
- `ripple_estimate`：buck ΔI·ESR+ΔI/(8fC)；boost Iout·D/(fC)+ESR·I_peak（保守上界）。
- `thermal_estimate`：集中参数温升（非热仿真），对照 NTC 阈值。
- `simulate_steady`：理想开关固定占空比稳态仿真（欧拉），交叉验证纹波/效率；**不含厂商环路模型，闭环稳定性不得据此断言**。
- 默认寄生参数是占位估算，真实 BOM 落定必须显式传参重算。

## 5 工具能力
library_resolve 真机官方库查引脚/封装（available，4.1.123 实测）；scaffold/buck_boost 计算+稳态仿真（available）；scaffold/design_pins 设计契约引脚补全+按键引脚修正（available，F-05 资产）；design_check/id_chain（available）；netlist 比对/DRC 真机（available，eprj3 脚本）。

## 6 决策方法
候选按 datasheet 级证据取舍，不凭直觉：**选型三闸=参数边界→生命周期（NRFND 不推荐新设计即排除，如 MP1584）→官方库在库**（F-04：SY8089 耐压 5.5V 撞 12V 输入）。集成 FET 方案先查输出电压上限（TPS55288 系 22V 陷阱，见 Research/failures F-01）；I2C 数字设定优先于 PWM 模拟设定（步进精度/噪声）；外置 FET 换电流与热裕量。采样电阻偏离 datasheet 推荐值时，必须找到公式级依据（EVM 10mΩ/RS 缩放）并记录偏差与实物校准要求。

## 7 失败处理
- 输出电压上限/限流量程/最小限流不满足 → 换器件或改采样电阻，重算量程，不硬凑。
- 寄存器/引脚凭记忆 → 停下查 datasheet 引脚表与寄存器表，查不到报错。
- 仿真与计算偏差 >10% → 查寄生参数与积分步长，不直接采信任一方。

## 8 经验案例与参考警戒
- F-01：TPS55288/TPS552882 LCSC 参数与 TI datasheet 均标输出 0.8–22V、OVP 22.5–24.5V；"集成 FET+I2C 最简"直觉在 24V 需求下直接失效。选型第一道闸是参数表，不是封装/价格。
- SC8815 是充电控制器：放电模式寄存器配置与充电默认态不同，照抄充电参考设计会默认开启充电。
- 输出电容 DC-bias 降容：50V 22µF X5R 在 24V 下有效容量约减半，纹波计算必须用降容后值。
- F-04：凭"常用料"记忆选辅助电源被库参数拦截（SY8089 5.5V）；替代料还要过生命周期闸（MP1584 NRFND）；终点 TPS54202（同步整流、无需外部续流二极管）。
- F-05：design.schema 的 pins 可选但 id_chain 必填——用 scaffold/design_pins.py 补全（IC 官方引脚表+通用件封装规则）；**四脚轻触按键 1/2 同端、3/4 同端，网表开关两端必须 1+3**；accept 即使门未合并也结案 wp，晚到修订必须派新工作包。

## 9 验收方法
- 控制链五问完整到达执行器（SC8815 I2C 寄存器→功率级→INA226 再采样）。
- 保护矩阵 4×3 逐项可溯源；/CE 关断路径落到具体网络。
- 效率/纹波按计算+稳态仿真双证据，偏差与口径如实报告；实物测量待打样，未测直说。

## ID 链示例
R-POUT → D-TOPOLOGY → 预期网络(VBUS/功率级) → 施工批次 → 网表读回 → 损耗/纹波复算。改采样电阻时沿链重算限流量程与效率。
## 7 死路与判据注记（ITER-01 沉淀，别重踩）

- **仿真↔计算交叉验证只认导通子集口径**：`simulate_steady().eta_sim` 是上界（不含开关/栅驱/磁芯/静态），
  与 `loss_breakdown().eta`（全损）比会差 4–6pp，不是错误。用 `conduction_subset_eta()` 对比，判据 <3pp；
  仿真输出带 `eta_basis=conduction_subset` 字段，报告里必须写明口径。
- **P5 结案必须先跑 `wf.py netdiff`**：引擎会去 `03-tasks/*/02-build/netdiff.json` 找读回零差证据，
  没有就 `return_upstream`（field=netlist_diff）。空网络名=故意悬空 NC，归 `nc_unconnected` 不计差。
- **批次计划的网络名与设计拼写可以不同**：校验已 upper 归一（nCE/INTn 与 NCE/INTN 等价），
  但设计真相仍按原作者拼写保存，别为了过门去改设计命名。
- **真机入口先 preflight**：RealAdapter 会跑 `lceda-pro doctor`，connected=false 直接抛 BridgeDownError。
  客户端掉线先 `lceda-pro activate` 唤醒窗口，别靠重派工作包试错（会白烧 5–60s）。
- **build.js 的 stdout 是文本**：结构化回执只在 `--report` 文件里；adapter 已按 report 解析，
  自己调脚本时不要去找 stdout 的 JSON。
- **只做原理图要显式 schematic-only**：不传该参数会顺带落 placed-only PCB（无铜但越 P5 边界）；
  `pcb/` 为空目录才是 P5 该有的样子。
- **几何复用先过 `geometry_guard()`**：位号集合必须全等；分页表/板框仍写死在转换层，
  换料或加器件时先改转换层，别复用旧坐标。
