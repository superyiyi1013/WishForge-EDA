# 02-firmware — 升降压数控电源监督固件（STM32F103C8T6）

愿望探针交付板的配套固件：SC8815 四开关升降压配置/软启、INA226 双侧采样、
SSD1306 六项显示（Vin/Vout/Iout/Pout/η/模式）、按键设定（0.1V/0.1A 步进）、
监督层保护（OCP/OVP/SCP/OTP）与 hiccup 自恢复、设定掉电保存。

## 目录

| 路径 | 内容 |
|---|---|
| 01-src/stm32f103_regs.h | 寄存器级定义（RM0008 地址/位域，仅本工程外设） |
| 01-src/calc.h | 纯函数计算核（固件与 host_test 共用单一真相源） |
| 01-src/firmware.c | 驱动与状态机：I2C1/ADC1/SysTick/FLASH、SC8815、INA226、SSD1306、按键、保护、UI |
| 01-src/startup.c | 向量表 + Reset_Handler（无 CMSIS/HAL 依赖） |
| 02-build/stm32f103c8.ld | 63K Flash 链接（末页 1K 留设定保存）+ 20K SRAM |
| 02-build/Makefile | arm-none-eabi 构建 + host_test 目标 |
| 03-tests/test_contract.py | 需求契约参考测试（独立 Python 参考实现，**已执行 30/30 绿**） |
| 03-tests/host_test.c | calc.h 同口径 C harness（**本机无编译器，未执行**） |

## 引脚映射（与 design.json expected_netlist 一致）

| 功能 | MCU 脚 | 网络 |
|---|---|---|
| I2C1 SCL/SDA（SC8815 0x74 + INA226 0x40/0x41 + OLED 0x3C 共 bus） | PB6(42)/PB7(43) | SCL/SDA |
| /CE 关断（高=关断且禁 I2C；恢复必须先拉低再重配） | PB0(18) | nCE |
| SC8815 INT（开漏，100k 上拉） | PB1(19) | INTn |
| INA226 入/出 Alert | PB10(21)/PB11(22) | ALERT_IN/OUT |
| 按键 SET/UP/DOWN/OK（内部上拉，按下接地） | PA0–PA3(10–13) | KEY_* |
| NTC ADC1_IN4（10k 上分压 + 100nF） | PA4(14) | NTC_ADC |
| SWD | PA13(34)/PA14(37) | SWDIO/SWCLK |

## 关键契约（来源：04-P4/module_design.md §7）

- IBUS_LIM(A) = (SET+1)/256 × RATIO(6) × 10mΩ / RS1(5mΩ)；8A→SET170、0.5A→SET10、2A→SET42。
- VBUS DAC：N=4×SET+SET2+1，V=N×2mV×倍率（≤10.24V 用 5x，否则 12.5x）。**内部公式为推定（ASSUMED）**，打样后逐位核对。
- 上电序：/CE 高保持关断 → I2C 使能后写 EN_OTG=1、FB_SEL=0、DIS_OVP=0、默认 5V/2A → 软启。
- 保护双层：硬件层 SC8815 恒流/OVP/折返/OTP；监督层 MCU：I>Ilim×1.1 持续 20ms、V>Vset×1.1、
  短路判据 V<0.5Vset 且 I>0.9Ilim 持续 5ms、T≥85°C 关断；T≤70°C 且故障消除停 1s 后 hiccup 重试。
- INA226：CAL=0.00512/(I_LSB×R)；入侧 RS2=10mΩ→CAL512，出侧 RS1=5mΩ→CAL1024；I_LSB=1mA。
- η=Pout/(Vin×Iin)（R-IIN 口径），显示截顶 100%。

## 构建与测试

```bash
# ARM 目标（需 gcc-arm-none-eabi；本机未安装，未执行）
cd 02-build && make CROSS=arm-none-eabi-
# 宿主逻辑自测（任意 gcc/clang；本机无编译器，未执行）
make host_test
# 契约参考测试（已执行）
python ../03-tests/test_contract.py     # 30/30 passed
```

烧录：ST-Link 经 J4 SWD（PA13/PA14），BOOT0 下拉正常启动；或串口 ISP（BOOT0 拉高）。

## 验证状态（诚实边界）

- 已执行：test_contract.py 30/30（数值契约 + 保护时序 + CE 恢复顺序 + 步进夹取）。
- 未执行：ARM 编译、宿主 C 编译、实物烧录与联调、Flash 掉电保存实测、OLED 实屏观感。
- open_items：DIS_ShortFoldBack 位地址与 FREQ_SET 档位待完整寄存器表逐位核对（启动期不写该位，
  硬件默认折返=安全侧）；SC8815 状态寄存器地址未取证，INT 仅作事件提示不读因；
  3.3–3.6V 区 DAC ±2% 精度档下限之外需 MCU 依 INA226 实测微调 N（本版未实现微调环，列后续）。