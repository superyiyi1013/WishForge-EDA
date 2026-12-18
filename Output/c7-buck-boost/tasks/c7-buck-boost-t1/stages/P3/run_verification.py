"""P3 早期验证运行器：21 工作点损耗/纹波 + 热 + 3 点稳态仿真交叉验证。
复现：python Output/c7-buck-boost/tasks/c7-buck-boost-t1/stages/P3/run_verification.py
v2（2026-12-18，方案锁v2）：寄生参数替换为 P4 真实 BOM 声明值（REAL_PARASITICS）。
声明值依据：rds=3mΩ（CSD18540Q5B LCSC 2.6mΩ，栅驱5V=VDRV接VCC，保守上浮）；
dcr=3mΩ（SPM12565VT-4R7M-D 同系列量级上限，规格书待核）；rs_in=10mΩ/rs_out=5mΩ
（datasheet推荐+IBUS公式缩放，见D-SENSING/E-DS-SC8815-APP）；qg=25nC@5V、tr_tf=20ns
为保守声明值；fsw=400kHz（FREQ_SET档位待核，300kHz敏感性：纹波×4/3仍<50mVpp）。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / "EDA_Agent" / "src"))
from wishwright.scaffold import buck_boost as bb  # noqa: E402

VINS = [11.1, 12.0, 12.6]
VOUTS = [3.3, 5.0, 9.0, 12.0, 15.0, 20.0, 24.0]

REAL_PARASITICS = {
    "rds": 0.003, "dcr": 0.003, "rs_in": 0.010, "rs_out": 0.005,
    "L": 4.7e-6, "fsw": 400e3, "tr_tf": 20e-9, "qg": 25e-9, "vdrv": 5.0,
    "td": 20e-9, "vf": 0.7, "k_core": 0.08, "esr": 0.001,
    "p_aux": 0.35, "iq_ic": 0.003,
}


def c_eff_for(vout):
    # 输出陶瓷组 8×22µF/35V 1210 X5R：≤5V偏置有效约18µF/只=144µF；
    # 24V偏置有效约9µF/只=72µF；中间线性插值（保守）。bulk 2×100µF/35V铝电解
    # 只计低频储能，不计入400kHz纹波容量。esr取1mΩ（陶瓷组并联实测量级，保守）。
    if vout <= 5.0:
        return 144e-6
    return (144.0 - 72.0 * (vout - 5.0) / 19.0) * 1e-6


def main():
    rows = []
    for vin, vout, iout in bb.operating_points(VINS, VOUTS):
        p = {**REAL_PARASITICS, "c_eff": c_eff_for(vout)}
        lb = bb.loss_breakdown(vin, vout, iout, p)
        rp = bb.ripple_estimate(vin, vout, iout, p)
        rows.append({"vin": vin, "vout": vout, "iout": round(iout, 3),
                     "mode": lb["mode"], "eta": round(lb["eta"], 4),
                     "loss_total_w": round(lb["loss_w"]["total"], 3),
                     "ripple_pp_mv": round(rp["ripple_pp_v"] * 1000, 2),
                     "dI_pp_a": round(lb["iL_ripple_pp"], 3),
                     "loss_w": {k: round(v, 4) for k, v in lb["loss_w"].items()}})
    peak_eta = max(r["eta"] for r in rows)
    worst_ripple = max(r["ripple_pp_mv"] for r in rows)
    worst_loss = max(rows, key=lambda r: r["loss_total_w"])
    th = bb.thermal_estimate(
        bb.loss_breakdown(worst_loss["vin"], worst_loss["vout"], worst_loss["iout"],
                          {**REAL_PARASITICS, "c_eff": c_eff_for(worst_loss["vout"])}),
        ambient_c=25.0)
    sims = []
    for vin, vout, iout in [(11.1, 3.3, 24 / 3.3), (12.6, 12.0, 2.0), (11.1, 24.0, 1.0)]:
        p = {**REAL_PARASITICS, "c_eff": c_eff_for(vout)}
        s = bb.simulate_steady(vin, vout, iout, p)
        calc = bb.loss_breakdown(vin, vout, iout, p)
        cr = bb.ripple_estimate(vin, vout, iout, p)
        lw = calc["loss_w"]
        pout = vout * iout
        eta_cond = pout / (pout + lw["cond"] + lw["dcr"] + lw["sense"])
        sims.append({"point": [vin, vout, round(iout, 3)],
                     "vout_mean": round(s["vout_mean"], 4),
                     "ripple_sim_mv": round(s["ripple_pp_v"] * 1000, 2),
                     "ripple_calc_mv": round(cr["ripple_pp_v"] * 1000, 2),
                     "eta_sim_cond_subset": round(s["eta_sim"], 4),
                     "eta_calc_cond_subset": round(eta_cond, 4),
                     "eta_dev_vs_cond_pct": round(abs(s["eta_sim"] - eta_cond) / eta_cond * 100, 2),
                     "eta_calc_full": round(calc["eta"], 4)})
    out = {"envelope": rows, "peak_eta": peak_eta, "worst_ripple_mv": worst_ripple,
           "worst_loss_point": worst_loss, "thermal": th, "sim_crosscheck": sims,
           "parasitics": REAL_PARASITICS,
           "parasitics_note": "P4真实BOM声明值（方案锁v2）；dcr/tr_tf/qg为保守声明，规格书核对列入open_items",
           "scope_note": "设计阶段证据；实物测量待打样；仿真不含厂商环路模型"}
    dst = Path(__file__).parent / "verification-calc.json"
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"peak_eta={peak_eta:.4f} worst_ripple={worst_ripple:.2f}mV "
          f"hotspot={th['hotspot_c']:.1f}C worst_loss={worst_loss['loss_total_w']}W "
          f"@{worst_loss['vin']}V->{worst_loss['vout']}V")
    for s in sims:
        print("SIM", s)
    print("saved:", dst)


if __name__ == "__main__":
    main()