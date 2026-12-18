"""Buck-Boost（SC8815 放电模式四开关同步升降压）确定性计算 + 理想开关稳态仿真。

纯算术/数值积分，零第三方依赖。非法输入抛错，不静默给数。
证据基线：E-DS-SC8815（放电模式 VBAT→VBUS，外置四管，10V 栅驱）。
默认寄生参数为占位估算，P4 真实 BOM 落定后必须替换重算（调用方显式传参）。

口径声明：
- 损耗分项为硬开关近似 + 导通/驱动/磁芯/采样/静态分项；不含 PCB 铜损与接触电阻（另计裕量）。
- 仿真为理想开关固定占空比稳态仿真（欧拉积分），交叉验证纹波与效率；
  不含 SC8815 内部平均电流环动态（厂商模型不可得），闭环稳定性不在本脚本断言范围。
- 实物测量待打样；本脚本输出属设计阶段证据。
"""
from __future__ import annotations

DEFAULT_PARASITICS = {
    "rds": 0.003,        # Ω，单管 Rds(on)@10V（P4 按真实 FET 替换）
    "dcr": 0.003,        # Ω，电感直流电阻
    "rs_in": 0.010,      # Ω，VBAT 侧采样电阻
    "rs_out": 0.005,     # Ω，VBUS 侧采样电阻
    "L": 4.7e-6,         # H
    "fsw": 400e3,        # Hz
    "tr_tf": 20e-9,      # s，开关上升+下降时间和（10V/2A 驱动估算）
    "qg": 30e-9,         # C，单管栅极电荷
    "vdrv": 10.0,        # V，SC8815 栅驱电压
    "td": 20e-9,         # s，死区时间
    "vf": 0.7,           # V，体二极管压降
    "k_core": 0.08,      # W/A²，磁芯损耗系数（P4 按电感规格书替换）
    "c_eff": 136e-6,     # F，输出电容有效值（含 DC-bias 降容，P4 核实）
    "esr": 0.002,        # Ω，输出电容等效串联电阻
    "p_aux": 0.35,       # W，MCU+OLED+INA226+辅助电源损耗合计
    "iq_ic": 0.003,      # A，SC8815 静态电流
}


def _pos(x, name):
    if not isinstance(x, (int, float)) or x <= 0:
        raise ValueError(f"{name} 必须为正数: {x!r}")
    return float(x)


def mode_of(vin: float, vout: float) -> str:
    _pos(vin, "vin"); _pos(vout, "vout")
    return "buck" if vout < vin else "boost"


def duty(vin: float, vout: float) -> float:
    """理想占空比：buck 为 D=Vout/Vin；boost 为 D_b=1-Vin/Vout。"""
    _pos(vin, "vin"); _pos(vout, "vout")
    return vout / vin if vout < vin else 1.0 - vin / vout


def inductor_ripple(vin: float, vout: float, L: float, fsw: float) -> float:
    """电感电流纹波 ΔI_L（峰峰值）。"""
    _pos(L, "L"); _pos(fsw, "fsw")
    d = duty(vin, vout)
    if vout < vin:
        return (vin - vout) * d / (L * fsw)
    return vin * d / (L * fsw)


def operating_points(vin_list, vout_list, p_rated=24.0, i_max=8.0):
    """额定工作点：Iout = min(i_max, p_rated/Vout)。"""
    _pos(p_rated, "p_rated"); _pos(i_max, "i_max")
    pts = []
    for vin in vin_list:
        for vout in vout_list:
            _pos(vin, "vin"); _pos(vout, "vout")
            pts.append((float(vin), float(vout), min(i_max, p_rated / vout)))
    return pts


def loss_breakdown(vin: float, vout: float, iout: float, p: dict | None = None) -> dict:
    """损耗分项与效率。boost 侧输入电流含效率迭代（3 轮收敛）。"""
    _pos(vin, "vin"); _pos(vout, "vout"); _pos(iout, "iout")
    q = dict(DEFAULT_PARASITICS); q.update(p or {})
    buck = vout < vin
    d = duty(vin, vout)
    dI = inductor_ripple(vin, vout, q["L"], q["fsw"])
    eta = 0.9
    for _ in range(3):
        iL = iout if buck else iout * vout / (vin * eta)
        iin = iL * d if buck else iL
        irms = (iL * iL + dI * dI / 12.0) ** 0.5
        p_cond = 2.0 * irms * irms * q["rds"]          # 两管交替+一管常通
        p_dcr = irms * irms * q["dcr"]
        p_sense = iout * iout * q["rs_out"] + iin * iin * q["rs_in"]
        vsw = vin if buck else vout
        p_sw = 0.5 * vsw * iL * q["tr_tf"] * q["fsw"]
        p_gate = 2.0 * q["qg"] * q["vdrv"] * q["fsw"]
        p_dead = 2.0 * q["fsw"] * iL * q["vf"] * q["td"]
        p_core = q["k_core"] * dI * dI
        p_fixed = q["iq_ic"] * vin + q["p_aux"]
        total = p_cond + p_dcr + p_sense + p_sw + p_gate + p_dead + p_core + p_fixed
        eta = iout * vout / (iout * vout + total)
    return {
        "mode": "buck" if buck else "boost", "duty": d, "iL_avg": iL, "iL_ripple_pp": dI,
        "i_in": iin, "eta": eta,
        "loss_w": {"cond": p_cond, "dcr": p_dcr, "sense": p_sense, "sw": p_sw,
                   "gate": p_gate, "dead": p_dead, "core": p_core, "fixed": p_fixed,
                   "total": total},
    }


def conduction_subset_eta(vin: float, vout: float, iout: float, p: dict | None = None) -> float:
    """导通路径子集效率（F-20）：只计 cond+dcr+sense，与 simulate_steady 的 eta_sim 可比。

    交叉验证的唯一正确基准。全损效率 loss_breakdown().eta 包含开关/栅驱/死区/磁芯/静态，
    与本函数不可直接比较（差 4–6pp 属模型上界差异，不是错误）。
    """
    res = loss_breakdown(vin, vout, iout, p)
    lw = res["loss_w"]
    subset = lw["cond"] + lw["dcr"] + lw["sense"]
    pout = iout * vout
    return pout / (pout + subset)


def ripple_estimate(vin: float, vout: float, iout: float, p: dict | None = None) -> dict:
    """输出纹波估算。buck：ΔI·ESR+ΔI/(8fC)；boost：Iout·D/(fC)+ESR·I_L_peak（保守上界）。"""
    q = dict(DEFAULT_PARASITICS); q.update(p or {})
    dI = inductor_ripple(vin, vout, q["L"], q["fsw"])
    if vout < vin:
        dv = dI * q["esr"] + dI / (8.0 * q["fsw"] * q["c_eff"])
    else:
        db = duty(vin, vout)
        res = loss_breakdown(vin, vout, iout, q)
        ipeak = res["iL_avg"] + dI / 2.0
        dv = iout * db / (q["fsw"] * q["c_eff"]) + q["esr"] * ipeak
    return {"ripple_pp_v": dv, "mode": mode_of(vin, vout), "dI_pp": dI}


def thermal_estimate(loss: dict, ambient_c: float = 25.0,
                     theta: dict | None = None) -> dict:
    """集中参数温升估算：θJA 为带铺铜经验值，P4/P6 按实际铜皮复核。"""
    th = {"fet_each": 40.0, "inductor": 30.0, "sense_out": 45.0, "ic": 35.0, "board": 22.0}
    th.update(theta or {})
    lw = loss["loss_w"]
    p_fet_each = (lw["cond"] + lw["sw"] + lw["gate"] / 2.0) / 4.0
    iout = loss["iL_avg"] if loss["mode"] == "buck" else loss["iL_avg"] * (1.0 - loss["duty"])
    rises = {
        "fet_each": p_fet_each * th["fet_each"],
        "inductor": (lw["dcr"] + lw["core"]) * th["inductor"],
        "sense_out": iout * iout * DEFAULT_PARASITICS["rs_out"] * th["sense_out"],
        "board": lw["total"] * th["board"],
    }
    hot = max(rises.values())
    return {"ambient_c": ambient_c, "rises_c": rises, "hotspot_c": ambient_c + hot,
            "note": "集中参数估算，非热仿真；NTC 阈值 85°C 对照 hotspot"}


def simulate_steady(vin: float, vout_target: float, iout: float,
                    p: dict | None = None, cycles: int = 3000, meas_cycles: int = 500,
                    steps_per_cycle: int = 400) -> dict:
    """理想开关固定占空比稳态仿真（欧拉）。测末段纹波/均值/效率。

    负载按恒阻 R=vout_target/iout。占空比取理想值（不含闭环修正），
    输出电压因寄生压降略低于目标——这正是真实损耗的体现，如实报告。
    物理口径（v1 修复 F-03）：电感电压用含 ESR 的端电压；rs_out 计入导通路径；
    rs_in 压降从输入电压扣除。仿真边界=功率级导通路径，eta_sim 为导通子集效率
    （上界）；开关/栅驱/磁芯/静态损耗不在理想开关模型内，见 loss_breakdown。
    """
    _pos(vin, "vin"); _pos(vout_target, "vout_target"); _pos(iout, "iout")
    q = dict(DEFAULT_PARASITICS); q.update(p or {})
    buck = vout_target < vin
    d = duty(vin, vout_target)
    T = 1.0 / q["fsw"]; dt = T / steps_per_cycle
    R = vout_target / iout
    r_on = 2.0 * q["rds"] + q["dcr"] + (q["rs_out"] if buck else 0.0)
    r_off = 2.0 * q["rds"] + q["dcr"] + q["rs_out"]
    iL = iout if buck else iout * vout_target / vin
    vC = vout_target
    # F-03c：导通步数整数化。浮点 t<t_on 比较在边界 epsilon 处会翻转一步
    # （0.5375→216/400=0.54），等效占空比误差被放大成输出电压偏移。
    n_on = int(round(d * steps_per_cycle))
    vmin = 1e9; vmax = -1e9; vsum = 0.0; isum = 0.0; n = 0
    start = (cycles - meas_cycles) * steps_per_cycle
    for k in range(cycles * steps_per_cycle):
        on = (k % steps_per_cycle) < n_on
        iin = iL if (buck and on) or (not buck) else 0.0
        vin_eff = vin - iin * q["rs_in"]
        rp = r_on if on else r_off
        # 旧状态端电压（供电感电压方程）；ESR 代数消元精确
        if buck or not on:
            vout = (vC + iL * q["esr"]) / (1.0 + q["esr"] / R)
        else:
            vout = vC / (1.0 + q["esr"] / R)
        if buck:
            vL = (vin_eff - iL * rp - vout) if on else (-iL * rp - vout)
        else:
            vL = (vin_eff - iL * rp) if on else (vin_eff - iL * rp - vout)
        iL += vL / q["L"] * dt  # 辛欧拉：先更新电流，消除显式欧拉能量泵升（F-03b）
        if iL < 0:  # 固定占空比轻载可能进入 DCM，如实截断报告
            iL = 0.0
        if buck or not on:
            vout = (vC + iL * q["esr"]) / (1.0 + q["esr"] / R)
            iC = iL - vout / R
        else:
            vout = vC / (1.0 + q["esr"] / R)
            iC = -vout / R
        vC += iC / q["c_eff"] * dt
        if k >= start:
            vmin = min(vmin, vout); vmax = max(vmax, vout)
            vsum += vout; isum += iin; n += 1
    vmean = vsum / n; imean = isum / n
    pout = vmean * vmean / R
    return {"mode": "buck" if buck else "boost", "vout_mean": vmean,
            "ripple_pp_v": vmax - vmin, "i_in_mean": imean,
            "eta_sim": pout / (vin * imean) if imean > 0 else 0.0,
            "eta_basis": "conduction_subset",
            "eta_sim_scope": "导通路径子集效率（上界）；开关/栅驱/磁芯/静态损耗见loss_breakdown",
            "duty_quantization": f"±{0.5 / steps_per_cycle:.4f}（时间网格半步）",
            "note": "理想开关固定占空比稳态仿真；不含厂商环路模型；闭环会补偿固定占空比压降"}