# C7 升降压数控电源 · P4 模块设计书（DES-C7BB-01 v1，方案锁 v2）

需求锁 REQ-C7BB-001 v1；设计契约 design.json（103 器件 / 50 网络）；器件证据 E-LIB-SC8815 / E-LIB-P4-DEVICES / E-PASSIVE / E-DS-SC8815-APP；引脚表 evidence/research/p4-pin-tables.json。

## 1 拓扑与工作模式

SC8815 工作于**放电模式**（EN_OTG=1）：VBAT 脚侧=输入 11.1–12.6V，VBUS 脚侧=输出 3.3–24V。四开关：Q1 buck 高侧(HD1/SW1)、Q2 buck 低侧(LD1/SW1)、Q3 boost 低侧(LD2/SW2)、Q4 boost 高侧(HD2/SW2)，L1 4.7µH 接 SW1–SW2。Vin<Vout 升压、Vin>Vout 降压由芯片自动换模（R-MODE）；MCU 按 Vout 与 Vin 比较（±0.3V 滞回）显示模式。

## 2 M-PWR 功率级

- **栅驱 5V**：datasheet 明确 CP 电荷泵不推荐→CP(3) 悬空，VDRV(25) 直连 VCC(24)（内部 5V LDO，25mA）。CVCC 2.2µF＋CVDRV 100nF。CSD18540Q5B LCSC 导通电阻 2.6mΩ，设计取 3mΩ 保守值（P3 v2 已用）。
- 栅阻 RG1–RG4=2Ω（EVM BOM 值），近 MOS 放置；SW1/SW2 吸收预留 RSN 0Ω＋CSN NC（EVM 默认 DNP，按 EMI 实测调整）。
- 自举 CBT1/CBT2=100nF/50V（BT1–SW1、BT2–SW2，datasheet 指定）。
- **COMP=RC1 10k＋CC1 22nF 串联到 GND**（EVM 验证配置）。
- 采样：RS1=5mΩ/2512/1W（输出侧，**偏离 datasheet 推荐 10mΩ**——IBUS 公式含 10mΩ/RS1 缩放因子，8A 限流必需；限流精度实物校准，open_item）；RS2=10mΩ（输入侧，符合推荐）。SNS1P/SNS1N、SNS2P/SNS2N 经 0Ω 跳线 Kelvin 接采样电阻焊盘，差分 100nF（CSNS1/CSNS2）。
- 电容组：输入 CI1–CI6 10µF/25V 1206＋CB1 100µF/35V 铝电解＋近 Q1 100nF×2；输出 CO1–CO8 22µF/35V 1210＋CB2/CB3 100µF/35V＋近 Q4 100nF×2。DC-bias 降容：输出有效 144µF(≤5V)→72µF(24V)，P3 v2 纹波 22.56mVpp  worst。
- U1 引脚电容：VBAT(19) 1µF/25V、VBUS(31) 1µF/50V 贴近 PGND；VBATS(16) Kelvin 到输入端子；AGND(12)/PGND(26)/EP(33) 在 EP 热焊盘下汇接。
- 未用脚：GPO(2) NC；FB(14) NC（FB_SEL=0 内部设压）；ACIN(6) 100nF 到 GND；INDET(5) 100k 到 GND；ADIN(13) GND；PGATE/DITHER(4) 100nF 到 GND（展频预留）。

## 3 M-CTRL MCU 引脚分配（STM32F103C8T6，HSI 8MHz 无晶振）

| 功能 | 引脚 | 网络 |
|---|---|---|
| I2C1 SCL/SDA（4.7k 上拉 3V3） | PB6(42)/PB7(43) | SCL/SDA |
| /CE 关断控制（100k 下拉，SC8815 内部亦下拉） | PB0(18) | nCE |
| SC8815 INT（100k 上拉 3V3，开漏） | PB1(19) | INTn |
| INA226 入/出 Alert（10k 上拉） | PB10(21)/PB11(22) | ALERT_IN/OUT |
| 按键 SET/UP/DOWN/OK（内部上拉，按下接地） | PA0–PA3(10–13) | KEY_* |
| NTC ADC1_IN4（10k 1% 上分压＋100nF） | PA4(14) | NTC_ADC |
| SWDIO/SWCLK | PA13(34)/PA14(37) | J4 |
| BOOT0 10k 下拉；NRST 100nF＋10k 上拉；VBAT(1) 接 3V3 | — | — |

去耦：VDD 100nF×4＋4.7µF；VDDA 1µF＋100nF。PD0/PD1（OSC）NC。

## 4 M-SENSE 采样与效率

- U3 输入侧 INA226，地址 **0x40**（A1=A0=GND）：VIN+→VIN（端子侧）、VIN-→VIN_PWR（功率侧）、VBUS 脚→VIN；与 RS2 共用采样电阻。
- U4 输出侧，地址 **0x41**（A1=GND、A0=VS+）：VIN+→VOUT_PWR、VIN-→VOUT（端子侧）、VBUS 脚→VOUT；与 RS1 共用。
- 显示效率 η=Pout/(Vin×Iin)（R-IIN 输入侧采流派生，C-01 口径）。INA226 36V 共模覆盖 24V 输出。

## 5 M-UI 显示与按键

J3 4P（1 GND / 2 3V3 / 3 SCL / 4 SDA）接外置 SSD1306 OLED 模组（0x3C，模组不计 BOM）。显示：Vin/Vout/Iout/Pout/η/模式/限流设定/故障码。按键状态机：SET 切换设定项（电压→限流→退出），UP/DOWN 短按步进 0.1V/0.1A、长按 500ms 后 10Hz 加速，OK 确认写入寄存器；设定掉电保存 Flash（固件阶段）。

## 6 M-AUX 辅助电源（D-AUXPOWER v2）

TPS54202DDCR（同步整流、500kHz、内部补偿，TI datasheet 确认无需外部二极管）：VIN←输入侧；EN 经 REN 100k 接 VIN 常使能；FB 基准 0.596V，RAUX_T 45.3k/RAUX_B 10k→3.301V；CBOOT 100nF；L2 4.7µH/1A；输入 10µF＋100nF，输出 22µF/10V×2。MCU/INA/OLED 常供电，不随输出设定变化。

## 7 固件接口契约（SC8815，I2C 7bit 0x74）

**已取证寄存器**（datasheet §10）：0x01/0x02 VBUSREF_I_SET/SET2；0x05 IBUS_LIM_SET；0x08 RATIO；0x09 CTRL0（bit7 EN_OTG、FREQ_SET、DT_SET）；0x0A CTRL1（bit4 FB_SEL、bit2 DIS_OVP）；0x0B CTRL2（EN_DITHER、SLEW_SET）。

**换算公式**：
- IBUS_LIM(A) = (SET+1)/256 × IBUS_RATIO × 10mΩ/RS1。RS1=5mΩ、RATIO=6 时量程 0–12A、步进 46.9mA：8A→SET=170（实际 8.016A）；0.5A→SET=10（0.516A，>0.3A 下限）；默认 2A→SET=42。
- VBUS 内部 DAC：码值 N=4×SET+SET2+1，VBUS=N×2mV×倍率（5x 步进 10mV / 12.5x 步进 25mV；与 EVM 默认 5V 及 datasheet 档位交叉自洽，**内部公式为推定，固件实现前逐位核对**）。5V→SET=124,SET2=3(5x)；24V→SET=239,SET2=3(12.5x)；3.3V→SET=82,SET2=1(5x)。
- 档位切换：Vout≤10.24V 用 5x，>10.24V 用 12.5x；3.3–3.6V 区靠 MCU 对 INA226 实测微调 N（±2% 精度档下限 3.6V 之外）。

**上电序列**：PSTOP 硬件 100k 上拉 VCC（禁默认充电）→ /CE 内部下拉=使能但 EN_OTG 默认 0=无输出（安全 0V）→ MCU 启动 → I2C 写 EN_OTG=1、FB_SEL=0、DIS_OVP=0、VBUSREF=5V 默认、IBUS=2A 默认 → 带载启动时 DIS_ShortFoldBack=1、启动后回 0 → 软启 ~10ms → 输出 5V。

**保护流程**（双层，矩阵见 design.json）：硬件层 SC8815 恒流/OVP/短路折返 hiccup/OTP；监督层 MCU 读 INA226＋NTC：I>限流+10% 持续 20ms、V>Vset×1.1、T≥85°C → 拉高 /CE 关断（**/CE 高同时禁 I2C，恢复必须先拉低再重配**）；T≤70°C/故障消除后 hiccup 重试自恢复。INT 脚故障中断辅助判因。

## 8 布局约束（datasheet §9.6，P6 执行）

驱动信号 ≥15mil；HDx 与 SWx 并行近走；LDx 与 PGND 并行/近铺铜；LDx–HDx、LDx–SWx 留宽 PGND 隔离；栅阻近 MOS；1µF 引脚电容近 IC 短接地；功率/模拟分区，星型汇接于 U1 EP；采样 Kelvin 走线远离 SW 节点。

## 9 验证状态

已执行：P3 v2 真实 BOM 声明参数 21 工作点（峰值 η97.13%、worst 纹波 22.56mVpp、hotspot 65.7°C）＋3 点稳态仿真交叉（偏差 0.01–0.42%）。未执行：闭环动态、实物电气/热测量（待打样）、FREQ_SET 档位与 DIS_ShortFoldBack 位地址逐位核对、电感 DCR/FET 开关参数规格书核对——均列 open_items，不冒充。