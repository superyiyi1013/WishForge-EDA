/* calc.h — 纯函数计算核（单一真相源：固件与 host_test.c 共用）
 * 常数来源：module_design.md §7 固件接口契约（SC8815 datasheet §10 已取证寄存器 + 推定 DAC 公式，
 * 推定部分标注 ASSUMED，打样后逐位核对）；INA226 datasheet SBOS547；NTC B3950 10k。
 */
#ifndef CALC_H
#define CALC_H
#include <stdint.h>
#include <math.h>

#define RS1_OHM      0.005   /* 输出侧采样电阻 */
#define RS2_OHM      0.010   /* 输入侧采样电阻 */
#define IBUS_RATIO   6.0     /* SC8815 RATIO 寄存器设定值 */
#define VOUT_MIN     3.3
#define VOUT_MAX     24.0
#define ILIM_MIN     0.5
#define ILIM_MAX     8.0
#define STEP_V       0.1
#define STEP_I       0.1
#define GEAR5_MAX    10.24   /* 5x 档上限；>10.24 用 12.5x */
#define OVP_FACTOR   1.1     /* R-OVP：Vout > Vset*1.1 */
#define OCP_FACTOR   1.1     /* 监督层过流：I > Ilim*1.1 持续 20ms */
#define OCP_MS       20
#define SCP_MS       5
#define OTP_ON_C     85.0    /* R-OTP 关断 */
#define OTP_OFF_C    70.0    /* R-OTP 恢复 */
#define MODE_HYST_V  0.2     /* 模式判定滞环，避免边界抖动 */

/* ---- SC8815 IBUS_LIM：IBUS(A) = (SET+1)/256 * RATIO * 10mΩ / RS1 ---- */
static inline int ibus_set_from_amp(double a)
{
    double s = a * 256.0 * RS1_OHM / (IBUS_RATIO * 0.010) - 1.0;
    int set = (int)(s + 0.5);
    if (set < 0) set = 0;
    if (set > 255) set = 255;
    return set;
}
static inline double ibus_amp_from_set(int set)
{
    return (set + 1) / 256.0 * IBUS_RATIO * 0.010 / RS1_OHM;
}

/* ---- SC8815 VBUS DAC（ASSUMED：N=4*SET+SET2+1，VBUS=N*2mV*倍率） ---- */
static inline double vbus_gear(double v) { return v <= GEAR5_MAX ? 5.0 : 12.5; }
static inline void vbus_code(double v, int *set, int *set2)
{
    double step = vbus_gear(v) * 0.002;
    int n = (int)(v / step + 0.5);
    if (n < 1) n = 1;
    if (n > 1023) n = 1023;
    *set = (n - 1) >> 2;
    *set2 = (n - 1) & 3;
}
static inline double vbus_from_code(int set, int set2, double gear)
{
    return (4 * set + set2 + 1) * 0.002 * gear;
}

/* ---- 工作模式（R-MODE）：输入低于设定升压、高于设定降压 ---- */
typedef enum { MODE_BUCK = 0, MODE_BOOST = 1, MODE_TRANS = 2 } work_mode_t;
static inline work_mode_t mode_decide(double vin, double vset)
{
    if (vin > vset + MODE_HYST_V) return MODE_BUCK;
    if (vin < vset - MODE_HYST_V) return MODE_BOOST;
    return MODE_TRANS;
}

/* ---- INA226（SBOS547）：shunt LSB 2.5uV；CAL=0.00512/(I_LSB*R)；bus LSB 1.25mV ---- */
static inline uint16_t ina226_cal(double rshunt, double i_lsb)
{
    return (uint16_t)(0.00512 / (i_lsb * rshunt));
}
static inline double ina226_current(int16_t raw, double i_lsb) { return raw * i_lsb; }
static inline double ina226_bus(uint16_t raw) { return raw * 0.00125; }
static inline double ina226_power(uint16_t raw, double i_lsb) { return raw * 25.0 * i_lsb; }

/* ---- 效率（R-IIN 口径：η=Pout/(Vin*Iin)） ---- */
static inline double efficiency(double pout, double vin, double iin)
{
    double pin = vin * iin;
    if (pin <= 1e-6) return 0.0;
    double e = pout / pin;
    return e > 1.0 ? 1.0 : e;   /* 采样误差截顶，显示不超 100% */
}

/* ---- NTC：10k 上分压 + NTC 10k B3950 下臂；ADC 12bit ---- */
static inline double ntc_res(double adc)
{
    if (adc >= 4095.0) return 1e9;
    if (adc <= 0.0) return 0.0;
    return 10000.0 * adc / (4095.0 - adc);
}
static inline double ntc_temp_c(double r)
{
    if (r <= 0.0) return -273.0;
    double inv = 1.0 / 298.15 + log(r / 10000.0) / 3950.0;
    return 1.0 / inv - 273.15;
}

/* ---- 设定步进与夹取（R-STEP/R-VOUT/R-ILIM） ---- */
static inline double clamp_v(double v)
{
    if (v < VOUT_MIN) v = VOUT_MIN;
    if (v > VOUT_MAX) v = VOUT_MAX;
    return round(v * 10.0) / 10.0;
}
static inline double clamp_i(double i)
{
    if (i < ILIM_MIN) i = ILIM_MIN;
    if (i > ILIM_MAX) i = ILIM_MAX;
    return round(i * 10.0) / 10.0;
}

/* ---- 监督层保护判据（硬件层 SC8815 恒流/OVP/折返/OTP 之外的第二层） ---- */
static inline int prot_ocp(double iout, double ilim) { return iout > ilim * OCP_FACTOR; }
static inline int prot_ovp(double vout, double vset) { return vout > vset * OVP_FACTOR; }
static inline int prot_scp(double vout, double vset, double iout, double ilim)
{
    return vout < 0.5 * vset && iout > 0.9 * ilim;
}
static inline int prot_otp_on(double t) { return t >= OTP_ON_C; }
static inline int prot_otp_off(double t) { return t <= OTP_OFF_C; }
#endif