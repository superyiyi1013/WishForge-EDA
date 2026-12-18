"""F-03b 诊断：24V boost 点伏秒/电荷平衡与漂移检查。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[6] / "EDA_Agent" / "src"))
from wishwright.scaffold import buck_boost as bb

q = dict(bb.DEFAULT_PARASITICS); q["c_eff"] = 136e-6
vin, vt, iout = 11.1, 24.0, 1.0
d = bb.duty(vin, vt); T = 1 / q["fsw"]; dt = T / 400
R = vt / iout
r_on = 2 * q["rds"] + q["dcr"]; r_off = r_on + q["rs_out"]
iL = iout * vt / vin; vC = vt
t_on = d * T
cyc = 12000
vs_sum = ic_sum = 0.0; il_sum = vc_sum = vo_sum = 0.0; on_n = 0; n = 0
hist = []
for k in range(cyc * 400):
    t = (k % 400) * dt; on = t < t_on
    iin = iL
    ve = vin - iin * q["rs_in"]
    rp = r_on if on else r_off
    vout = (vC + iL * q["esr"]) / (1 + q["esr"] / R) if not on else vC / (1 + q["esr"] / R)
    vL = (ve - iL * rp) if on else (ve - iL * rp - vout)
    iL += vL / q["L"] * dt
    if iL < 0: iL = 0.0
    if not on:
        vout = (vC + iL * q["esr"]) / (1 + q["esr"] / R); iC = iL - vout / R
    else:
        vout = vC / (1 + q["esr"] / R); iC = -vout / R
    vC += iC / q["c_eff"] * dt
    if k >= (cyc - 100) * 400:
        vs_sum += vL * dt; ic_sum += iC * dt
        il_sum += iL; vc_sum += vC; vo_sum += vout; on_n += int(on); n += 1
    if k % (2000 * 400) == 0:
        hist.append((k // 400, round(vC, 5), round(iL, 5)))
print("D_ideal", d, "on_steps", on_n / 100)
print("last100cyc: voltsec_sum", vs_sum / 100, "chargeseq_sum", ic_sum / 100)
print("mean iL", il_sum / n, "mean vC", vc_sum / n, "mean vout", vo_sum / n)
print("drift hist (cycle, vC, iL):", hist)
print("analytic expect vC ~ 23.90")