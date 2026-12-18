/* host_test.c — calc.h 契约核宿主自测（任意 gcc/clang + libm）
 * 本机无 C 编译器：本 harness 已提供但未执行；Python 参考测试见 test_contract.py（已执行）。
 * 期望值来源：module_design.md §7 契约 + SC8815/INA226 datasheet 公式。
 */
#include <stdio.h>
#include <math.h>
#include "calc.h"

static int fails;
#define CHECK(cond, msg) do { if (!(cond)) { printf("FAIL %s\n", msg); fails++; } } while (0)
#define NEAR(a, b, tol) (fabs((a) - (b)) <= (tol))

int main(void)
{
    /* R-ILIM：IBUS 码值与量程 */
    CHECK(ibus_set_from_amp(8.0) == 170, "8A->SET170");
    CHECK(ibus_set_from_amp(0.5) == 10, "0.5A->SET10");
    CHECK(ibus_set_from_amp(2.0) == 42, "2A->SET42");
    CHECK(NEAR(ibus_amp_from_set(170), 8.015625, 1e-6), "SET170->8.016A");
    CHECK(NEAR(ibus_amp_from_set(10), 0.515625, 1e-6), "SET10->0.516A");
    CHECK(ibus_set_from_amp(0.0) == 0, "0A clamp");
    CHECK(ibus_set_from_amp(99.0) == 255, "over clamp");

    /* R-VOUT/R-STEP：DAC 码值与档位 */
    int s, s2;
    vbus_code(5.0, &s, &s2);   CHECK(s == 124 && s2 == 3, "5V code");
    vbus_code(24.0, &s, &s2);  CHECK(s == 239 && s2 == 3, "24V code");
    vbus_code(3.3, &s, &s2);   CHECK(s == 82 && s2 == 1, "3.3V code");
    CHECK(vbus_gear(10.24) == 5.0 && vbus_gear(10.3) == 12.5, "gear boundary");
    for (double v = 3.3; v <= 24.0; v += 0.1) {
        vbus_code(v, &s, &s2);
        double back = vbus_from_code(s, s2, vbus_gear(v));
        CHECK(NEAR(back, v, vbus_gear(v) * 0.002 / 2 + 1e-9), "dac roundtrip");
    }

    /* R-MODE */
    CHECK(mode_decide(12.0, 5.0) == MODE_BUCK, "buck");
    CHECK(mode_decide(12.0, 15.0) == MODE_BOOST, "boost");
    CHECK(mode_decide(12.0, 12.0) == MODE_TRANS, "trans");

    /* INA226 校准与换算 */
    CHECK(ina226_cal(0.010, 0.001) == 512, "CAL in");
    CHECK(ina226_cal(0.005, 0.001) == 1024, "CAL out");
    CHECK(NEAR(ina226_bus(9600), 12.0, 1e-9), "bus 12V");
    CHECK(NEAR(ina226_current(2000, 0.001), 2.0, 1e-9), "cur 2A");
    CHECK(NEAR(ina226_power(960, 0.001), 24.0, 1e-9), "pwr 24W");

    /* R-EFF 口径 */
    CHECK(NEAR(efficiency(24.0, 12.0, 2.2), 24.0 / 26.4, 1e-9), "eta");
    CHECK(efficiency(24.0, 12.0, 0.0) == 0.0, "eta guard");
    CHECK(efficiency(30.0, 12.0, 2.0) == 1.0, "eta cap");

    /* NTC */
    CHECK(NEAR(ntc_temp_c(10000.0), 25.0, 1e-6), "ntc 25C");
    double r85 = 10000.0 * exp(3950.0 * (1.0 / 358.15 - 1.0 / 298.15));
    double adc85 = 4095.0 * r85 / (10000.0 + r85);
    CHECK(NEAR(ntc_temp_c(ntc_res(adc85)), 85.0, 0.01), "ntc 85C roundtrip");

    /* R-STEP/R-VOUT/R-ILIM 夹取 */
    CHECK(clamp_v(3.25) == 3.3 && clamp_v(24.05) == 24.0, "v clamp");
    CHECK(clamp_i(0.45) == 0.5 && clamp_i(8.05) == 8.0, "i clamp");
    CHECK(clamp_v(5.05) == 5.1 || clamp_v(5.05) == 5.0, "v grid");  /* 银行家舍入边界容许 */

    /* 保护判据 */
    CHECK(prot_ocp(8.9, 8.0) && !prot_ocp(8.8, 8.0), "ocp threshold");
    CHECK(prot_ovp(5.6, 5.0) && !prot_ovp(5.5, 5.0), "ovp threshold");
    CHECK(prot_scp(2.0, 5.0, 7.5, 8.0) && !prot_scp(4.0, 5.0, 7.5, 8.0), "scp");
    CHECK(prot_otp_on(85.0) && !prot_otp_on(84.9), "otp on");
    CHECK(prot_otp_off(70.0) && !prot_otp_off(70.1), "otp off");

    printf(fails ? "HOST_TEST FAIL %d\n" : "HOST_TEST ALL PASS\n", fails);
    return fails ? 1 : 0;
}