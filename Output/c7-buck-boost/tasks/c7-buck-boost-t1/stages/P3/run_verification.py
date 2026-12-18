"""P3 早期验证运行器：21 工作点损耗/纹波 + 热 + 3 点稳态仿真交叉验证。
复现：python Output/c7-buck-boost/tasks/c7-buck-boost-t1/stages/P3/run_verification.py
寄生参数为占位估算（DEFAULT_PARASITICS），P4 真实 BOM 落定后显式传参重算。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / "EDA_Agent" / "src"))
from wishwright.scaffold import buck_boost as bb  # noqa: E402

VINS = [11.1, 12.0, 12.6]
VOUTS = [3.3, 5.0, 9.0, 12.0, 15.0, 20.0, 24.0]


def c_eff_for(vout):
    # 50V 22µF X5R×3 + 100µF 聚合物；低压偏置降容可忽略，24V 偏置约减半（P4 核实规格书）
    return 166e-6 if vout <= 5.0 else 136e-6


def main():
    rows = []
    for vin, vout, iout in bb.operating_points(VINS, VOUTS):
        p = {"c_eff": c_eff_for(vout)}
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
                          {"c_eff": c_eff_for(worst_loss["vout"])}), ambient_c=25.0)
    sims = []
    for vin, vout, iout in [(11.1, 3.3, 24 / 3.3), (12.6, 12.0, 2.0), (11.1, 24.0, 1.0)]:
        s = bb.simulate_steady(vin, vout, iout, {"c_eff": c_eff_for(vout)})
        calc = bb.loss_breakdown(vin, vout, iout, {"c_eff": c_eff_for(vout)})
        cr = bb.ripple_estimate(vin, vout, iout, {"c_eff": c_eff_for(vout)})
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
           "parasitics_note": "占位估算参数；P4 真实 BOM 替换重算",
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