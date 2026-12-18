"""buck_boost 计算/仿真回归（探针 c7 P3 催生，含 F-03 红→绿反例）。"""
import unittest

from wishwright.scaffold import buck_boost as bb


class TestBuckBoostCalc(unittest.TestCase):
    def test_duty_and_mode(self):
        self.assertEqual(bb.mode_of(12, 5), "buck")
        self.assertEqual(bb.mode_of(11.1, 24), "boost")
        self.assertAlmostEqual(bb.duty(12, 6), 0.5)
        self.assertAlmostEqual(bb.duty(10, 20), 0.5)

    def test_invalid_inputs_raise(self):
        cases = [(bb.duty, (0, 5)), (bb.duty, (12, -1)),
                 (bb.inductor_ripple, (12, 5, 0, 4e5)),
                 (bb.loss_breakdown, (12, 5, 0)),
                 (bb.simulate_steady, (12, 5, -1))]
        for f, a in cases:
            with self.assertRaises(ValueError):
                f(*a)

    def test_operating_points_rated(self):
        pts = bb.operating_points([11.1], [3.3, 24.0])
        self.assertAlmostEqual(pts[0][2], 24 / 3.3, places=6)
        self.assertAlmostEqual(pts[1][2], 1.0)

    def test_loss_eta_bounds(self):
        for vin, vout, i in [(11.1, 3.3, 7.27), (12, 12, 2), (11.1, 24, 1)]:
            r = bb.loss_breakdown(vin, vout, i)
            self.assertGreater(r["eta"], 0.8)
            self.assertLess(r["eta"], 1.0)
            self.assertGreater(r["loss_w"]["total"], 0)

    def test_ripple_positive_both_modes(self):
        for vin, vout in [(11.1, 3.3), (11.1, 24)]:
            r = bb.ripple_estimate(vin, vout, 1.0)
            self.assertGreater(r["ripple_pp_v"], 0)

    def test_sim_eta_physical_and_subset_consistent(self):
        # F-03 反例：v0 仿真 η=1.0019>1（电感电压漏 ESR 端电压、采样电阻未计入路径）。
        # 修复后断言：η_sim≤1，且与同口径导通子集计算偏差<3%。
        for vin, vout, i in [(11.1, 3.3, 24 / 3.3), (12.6, 12, 2), (11.1, 24, 1)]:
            s = bb.simulate_steady(vin, vout, i, cycles=1500, meas_cycles=300)
            self.assertLessEqual(s["eta_sim"], 1.0, f"η>1 @{vin}->{vout}")
            # F-03b 反例：显式欧拉能量泵升曾使 24V 点均值高于目标；固定占空比+损耗只允许跌落
            self.assertLessEqual(s["vout_mean"], vout + 1e-3,
                                 f"固定占空比均值不应高于目标 @{vin}->{vout}")
            c = bb.loss_breakdown(vin, vout, i)
            lw = c["loss_w"]
            pout = vout * i
            eta_cond = pout / (pout + lw["cond"] + lw["dcr"] + lw["sense"])
            dev = abs(s["eta_sim"] - eta_cond) / eta_cond
            self.assertLess(dev, 0.03, f"sim/calc 子集偏差 {dev:.3f} @{vin}->{vout}")


if __name__ == "__main__":
    unittest.main()