"""Buck 确定性计算脚手架回归：技能声称"模型不手算"，脚本必须真实存在且数值正确。

数值为手工独立推导的标准 Buck 公式，非仿真、非真机，静态期允许。
"""
import _bootstrap  # noqa: F401
import unittest

from wishwright.scaffold import buck


class TestBuckCalc(unittest.TestCase):
    def test_duty_cycle(self):
        self.assertAlmostEqual(buck.duty_cycle(12.0, 5.0), 5.0 / 12.0, places=6)

    def test_inductor_min(self):
        # L = (Vin-Vout)*D / (fsw*ΔI_L)，D=Vout/Vin
        vin, vout, fsw, dil = 12.6, 5.0, 200e3, 0.6
        expect = (vin - vout) * (vout / vin) / (fsw * dil)
        self.assertAlmostEqual(buck.inductor_min(vin, vout, fsw, dil), expect, places=9)
        self.assertAlmostEqual(buck.inductor_min(vin, vout, fsw, dil) * 1e6, 25.13, places=1)

    def test_peak_and_saturation(self):
        self.assertAlmostEqual(buck.inductor_peak(2.0, 0.6), 2.3, places=6)
        self.assertAlmostEqual(buck.saturation_required(2.3, margin=1.3), 2.99, places=6)

    def test_feedback_r_top(self):
        # Vout = Vref*(1+Rtop/Rbot) → Rtop = Rbot*(Vout/Vref - 1)
        self.assertAlmostEqual(buck.feedback_r_top(1.24, 5.0, 10e3), 10e3 * (5.0 / 1.24 - 1), places=3)

    def test_ripple_estimate(self):
        # ΔV ≈ ΔI*ESR + ΔI/(8*fsw*C)
        expect = 0.6 * 0.005 + 0.6 / (8 * 200e3 * 44e-6)
        self.assertAlmostEqual(buck.ripple_estimate(0.6, 0.005, 44e-6, 200e3), expect, places=6)

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            buck.duty_cycle(5.0, 12.0)  # 降压拓扑 Vout 必须低于 Vin
        with self.assertRaises(ValueError):
            buck.inductor_min(12.0, 5.0, 0, 0.6)


if __name__ == "__main__":
    unittest.main()