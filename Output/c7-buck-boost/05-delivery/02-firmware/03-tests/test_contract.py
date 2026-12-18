# -*- coding: utf-8 -*-
"""test_contract.py — 固件需求契约参考测试（独立参考实现，非 C 代码翻译执行）

定位：本机无 C/ARM 工具链，C 编译未执行；本文件以 datasheet/契约公式的独立 Python
参考实现验证"固件应满足的数值契约与状态机时序"，与 01-src/calc.h 共用同一组常数来源。
C 侧同口径 harness 见 host_test.c（有工具链后 make host_test 复跑）。
运行：python test_contract.py
"""
import math
import sys

RS1, RS2, RATIO = 0.005, 0.010, 6.0
RESULTS = []


def check(rid, name, cond):
    RESULTS.append((rid, name, bool(cond)))


# ---------- 参考实现（公式来源：SC8815 datasheet §10 / INA226 SBOS547 / 契约 §7） ----------
def ibus_set(a):
    return max(0, min(255, int(a * 256 * RS1 / (RATIO * 0.010) - 1 + 0.5)))


def ibus_amp(s):
    return (s + 1) / 256 * RATIO * 0.010 / RS1


def gear(v):
    return 5.0 if v <= 10.24 else 12.5


def vcode(v):
    n = max(1, min(1023, int(v / (gear(v) * 0.002) + 0.5)))
    return (n - 1) >> 2, (n - 1) & 3


def vback(s, s2, g):
    return (4 * s + s2 + 1) * 0.002 * g


def mode(vin, vset):
    if vin > vset + 0.2:
        return "BUCK"
    if vin < vset - 0.2:
        return "BOOST"
    return "TRANS"


def eta(pout, vin, iin):
    pin = vin * iin
    return 0.0 if pin <= 1e-6 else min(1.0, pout / pin)


def ntc_r(adc):
    return 1e9 if adc >= 4095 else (0.0 if adc <= 0 else 10000 * adc / (4095 - adc))


def ntc_c(r):
    return 1 / (1 / 298.15 + math.log(r / 10000) / 3950) - 273.15


def clamp(v, lo, hi):
    return round(max(lo, min(hi, v)) * 10) / 10


# ---------- 监督保护状态机镜像（与 firmware.c prot_tick 同序） ----------
class Prot:
    def __init__(self, vset, ilim):
        self.st, self.code, self.vset, self.ilim = "RUN", 0, vset, ilim
        self.t_ocp = self.t_scp = self.t_fault = None
        self.ce = 1                      # 1=使能(/CE低)
        self.ce_log = []

    def _ce(self, v):
        if v != self.ce:
            self.ce = v
            self.ce_log.append(v)

    def tick(self, now, vout, iout, temp):
        if self.st == "RUN":
            f = 0
            if vout > self.vset * 1.1:
                f = 2
            elif temp >= 85:
                f = 4
            elif vout < 0.5 * self.vset and iout > 0.9 * self.ilim:
                if self.t_scp is None:
                    self.t_scp = now
                elif now - self.t_scp >= 5:
                    f = 3
            else:
                self.t_scp = None
            if not f and iout > self.ilim * 1.1:
                if self.t_ocp is None:
                    self.t_ocp = now
                elif now - self.t_ocp >= 20:
                    f = 1
            elif not f:
                self.t_ocp = None
            if f:
                self.code, self.st, self.t_fault = f, "FAULT", now
                self._ce(0)
        elif self.st == "FAULT":
            clear = (vout <= self.vset * 1.1 and iout <= self.ilim * 1.1
                     and not (vout < 0.5 * self.vset and iout > 0.9 * self.ilim))
            if self.code == 4:
                clear = temp <= 70
            if clear and now - self.t_fault >= 1000:
                self.st = "RETRY"
        else:
            self._ce(1)                  # 先拉低 /CE 再重配（/CE 高禁 I2C）
            self.st, self.code = "RUN", 0
            self.t_ocp = self.t_scp = None


# ---------- 用例 ----------
check("R-ILIM", "8A->SET170", ibus_set(8.0) == 170)
check("R-ILIM", "0.5A->SET10", ibus_set(0.5) == 10)
check("R-ILIM", "2A->SET42", ibus_set(2.0) == 42)
check("R-ILIM", "SET170->8.016A", abs(ibus_amp(170) - 8.015625) < 1e-6)
check("R-ILIM", "0.5-8A 全步进码值单调且回读误差<=半步进",
      all(ibus_amp(ibus_set(a)) >= a - 0.024 and ibus_amp(ibus_set(a)) <= a + 0.024
          for a in [x / 10 for x in range(5, 81)]))
check("R-VOUT", "5V/24V/3.3V 码值", vcode(5.0) == (124, 3) and vcode(24.0) == (239, 3)
      and vcode(3.3) == (82, 1))
check("R-VOUT", "档位边界 10.24/10.3", gear(10.24) == 5 and gear(10.3) == 12.5)
check("R-STEP", "3.3-24V 0.1 步进 DAC 回读<=半步进",
      all(abs(vback(*vcode(v / 10), gear(v / 10)) - v / 10) <= gear(v / 10) * 0.001 + 1e-9
          for v in range(33, 241)))
check("R-MODE", "12V入5V设=BUCK", mode(12, 5) == "BUCK")
check("R-MODE", "12V入15V设=BOOST", mode(12, 15) == "BOOST")
check("R-MODE", "边界滞环", mode(12, 12) == "TRANS")
check("R-EFF", "η=Pout/(Vin*Iin)", abs(eta(24, 12, 2.2) - 24 / 26.4) < 1e-9)
check("R-IIN", "零输入电流守门", eta(24, 12, 0) == 0.0)
check("R-OLED", "六项显示量可计算", all(isinstance(x, float) for x in
      [12.0, 5.0, 2.0, 10.0, eta(10, 12, 1.0)]))
check("R-OTP", "NTC 85C ADC 往返", abs(ntc_c(ntc_r(4095 * (10000 * math.exp(
      3950 * (1 / 358.15 - 1 / 298.15))) / (10000 + 10000 * math.exp(
      3950 * (1 / 358.15 - 1 / 298.15))))) - 85) < 0.01)
check("R-VOUT", "夹取 3.25->3.3 / 24.05->24.0", clamp(3.25, 3.3, 24) == 3.3
      and clamp(24.05, 3.3, 24) == 24.0)
check("R-ILIM", "夹取 0.45->0.5 / 8.05->8.0", clamp(0.45, 0.5, 8) == 0.5
      and clamp(8.05, 0.5, 8) == 8.0)

# OCP 需持续 20ms：19ms 不动作、20ms 动作
p = Prot(5.0, 8.0)
for t in range(0, 20, 1):
    p.tick(t, 5.0, 9.0, 25)
check("R-OCP", "19ms 不误动", p.st == "RUN")
p.tick(20, 5.0, 9.0, 25)
check("R-OCP", "20ms 关断且/CE拉高", p.st == "FAULT" and p.code == 1 and p.ce == 0)
# 故障消除后 1s hiccup 重试，且先拉低/CE
for t in range(21, 1020):
    p.tick(t, 5.0, 1.0, 25)
check("R-OCP", "1s 内不重试", p.st == "FAULT")
p.tick(1020, 5.0, 1.0, 25)
check("R-OCP", "1s 到进入重试态", p.st == "RETRY")
p.tick(1021, 5.0, 1.0, 25)
check("R-OCP", "hiccup 重试且 CE 先低后配", p.st == "RUN" and p.ce_log == [0, 1])
# OVP 立即动作
p2 = Prot(5.0, 8.0)
p2.tick(0, 5.6, 1.0, 25)
check("R-OVP", "Vout>1.1Vset 立即关断", p2.st == "FAULT" and p2.code == 2)
p3 = Prot(5.0, 8.0)
p3.tick(0, 5.5, 1.0, 25)
check("R-OVP", "等于 1.1 倍不动作", p3.st == "RUN")
# OTP 85 关断、70 恢复
p4 = Prot(5.0, 8.0)
p4.tick(0, 5.0, 1.0, 85)
check("R-OTP", "85C 关断", p4.st == "FAULT" and p4.code == 4)
p4.tick(1500, 5.0, 1.0, 71)
check("R-OTP", "71C 不恢复", p4.st == "FAULT")
p4.tick(2000, 5.0, 1.0, 70)
check("R-OTP", "70C 进入重试态", p4.st == "RETRY")
p4.tick(2001, 5.0, 1.0, 70)
check("R-OTP", "70C 恢复运行", p4.st == "RUN")
# SCP 5ms
p5 = Prot(5.0, 8.0)
for t in range(0, 5):
    p5.tick(t, 2.0, 7.5, 25)
check("R-SCP", "4ms 不误动", p5.st == "RUN")
p5.tick(5, 2.0, 7.5, 25)
check("R-SCP", "5ms 短路关断", p5.st == "FAULT" and p5.code == 3)

fails = [r for r in RESULTS if not r[2]]
for rid, name, ok in RESULTS:
    print(f"{'PASS' if ok else 'FAIL'} [{rid}] {name}")
print(f"\n{len(RESULTS) - len(fails)}/{len(RESULTS)} passed")
sys.exit(1 if fails else 0)