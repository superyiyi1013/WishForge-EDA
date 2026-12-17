"""Buck 降压拓扑确定性计算（纯算术，非仿真、非真机，静态期允许）。

单位约定：电压 V、电流 A、频率 Hz、电感 H、电容 F、电阻 Ω、纹波 Vpp。
公式来源为标准 Buck 稳态关系；技能 domain/power/buck-digital-loop §4 引用本模块。
所有函数对非法输入抛 ValueError，不静默给数。
"""


def duty_cycle(vin: float, vout: float) -> float:
    """理想占空比 D = Vout/Vin（降压要求 0 < Vout < Vin）。"""
    if vin <= 0 or vout <= 0 or vout >= vin:
        raise ValueError(f"降压拓扑要求 0 < Vout < Vin，收到 Vin={vin}, Vout={vout}")
    return vout / vin


def inductor_min(vin: float, vout: float, fsw: float, delta_il: float) -> float:
    """最小电感 L = (Vin−Vout)·D / (fsw·ΔI_L)，取最大 Vin 工况。"""
    if fsw <= 0 or delta_il <= 0:
        raise ValueError("fsw 与 ΔI_L 必须为正")
    d = duty_cycle(vin, vout)
    return (vin - vout) * d / (fsw * delta_il)


def inductor_peak(iout: float, delta_il: float) -> float:
    """电感峰值电流 = 额定输出 + 半纹波。"""
    if iout < 0 or delta_il < 0:
        raise ValueError("电流不能为负")
    return iout + delta_il / 2.0


def saturation_required(peak: float, margin: float = 1.3) -> float:
    """饱和电流下限 = 峰值 × 裕量（技能默认 1.3）。"""
    if peak < 0 or margin < 1.0:
        raise ValueError("峰值非负且裕量 ≥1.0")
    return peak * margin


def feedback_r_top(vref: float, vout: float, r_bottom: float) -> float:
    """分压反馈上臂电阻：Vout = Vref·(1+Rtop/Rbot)。换基准必须重算。"""
    if vref <= 0 or r_bottom <= 0 or vout <= vref:
        raise ValueError("要求 Vref>0、Rbot>0、Vout>Vref")
    return r_bottom * (vout / vref - 1.0)


def ripple_estimate(delta_il: float, esr: float, cout: float, fsw: float) -> float:
    """输出纹波估算 ΔV ≈ ΔI·ESR + ΔI/(8·fsw·C)（不含 DC-bias 降容，真实 BOM 需另核）。"""
    if delta_il < 0 or esr < 0 or cout <= 0 or fsw <= 0:
        raise ValueError("参数非法")
    return delta_il * esr + delta_il / (8.0 * fsw * cout)