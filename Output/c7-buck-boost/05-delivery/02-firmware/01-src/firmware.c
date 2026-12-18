/* firmware.c — 升降压数控电源监督固件（STM32F103C8T6，寄存器级裸机，HSI 8MHz）
 * 职责：SC8815 配置/软启、INA226 双侧采样、SSD1306 六项显示、按键设定、
 *       监督层保护（OCP/OVP/SCP/OTP）与 hiccup 自恢复、设定掉电保存。
 * 硬件层保护由 SC8815 自身承担（恒流/OVP/短路折返/OTP），本固件为第二层监督。
 * 未决项（不冒充）：DIS_ShortFoldBack 位地址、FREQ_SET 档位、SC8815 状态寄存器地址
 *   待 datasheet 完整寄存器表逐位核对；见 04-README.md open_items。
 */
#include "stm32f103_regs.h"
#include "calc.h"

/* ================= SysTick / 延时 ================= */
static volatile uint32_t g_ms;
void SysTick_Handler(void) { g_ms++; }
static uint32_t millis(void) { return g_ms; }
static void delay_ms(uint32_t n) { uint32_t t = millis(); while (millis() - t < n) {} }

static void clock_init(void)
{
    /* HSI 8MHz 默认已开；SYSCLK=HSI，AHB/APB 不分频 */
    RCC_CFGR = 0;
    SYST_RVR = 8000u - 1u;          /* 1ms @8MHz */
    SYST_CVR = 0;
    SYST_CSR = 7;                   /* ENABLE|TICKINT|CLKSOURCE=HCLK */
}

/* ================= GPIO ================= */
#define PIN_KEY_SET   0
#define PIN_KEY_UP    1
#define PIN_KEY_DOWN  2
#define PIN_KEY_OK    3
#define PIN_NTC       4
#define PIN_NCE       0   /* PB0 */
#define PIN_INT       1   /* PB1 */
#define PIN_ALERT_IN  10  /* PB10 */
#define PIN_ALERT_OUT 11  /* PB11 */

static void gpio_init(void)
{
    RCC_APB2ENR |= RCC_APB2ENR_IOPAEN | RCC_APB2ENR_IOPBEN | RCC_APB2ENR_AFIOEN;
    /* PA0-3 按键：上拉输入（按下接地）；PA4 NTC：模拟输入 */
    gpio_cfg(&GPIOA_CRL, 0, 0x8); gpio_cfg(&GPIOA_CRL, 1, 0x8);
    gpio_cfg(&GPIOA_CRL, 2, 0x8); gpio_cfg(&GPIOA_CRL, 3, 0x8);
    GPIOA_ODR |= 0xFu;
    gpio_cfg(&GPIOA_CRL, 4, 0x0);
    /* PB0 nCE 推挽输出（先高=关断）；PB1/PB10/PB11 上拉输入 */
    gpio_cfg(&GPIOB_CRL, 0, 0x2);
    GPIOB_BSRR = (1u << PIN_NCE);           /* 复位期间保持关断 */
    gpio_cfg(&GPIOB_CRL, 1, 0x8);
    gpio_cfg(&GPIOB_CRH, 10, 0x8); gpio_cfg(&GPIOB_CRH, 11, 0x8);
    GPIOB_ODR |= (1u << PIN_INT) | (1u << PIN_ALERT_IN) | (1u << PIN_ALERT_OUT);
    /* PB6/PB7 I2C1 复用开漏 50MHz */
    gpio_cfg(&GPIOB_CRH, 6, 0xF); gpio_cfg(&GPIOB_CRH, 7, 0xF);
}
static void ce_set(int on)   /* on=1 使能（/CE 低）；on=0 关断（/CE 高，同时禁 I2C） */
{
    if (on) GPIOB_BSRR = (1u << (PIN_NCE + 16));
    else    GPIOB_BSRR = (1u << PIN_NCE);
}
static int key_raw(int i) { return ((GPIOA_IDR >> i) & 1u) == 0; }

/* ================= I2C1（100kHz，查询式带超时） ================= */
static void i2c_init(void)
{
    RCC_APB1ENR |= RCC_APB1ENR_I2C1EN;
    I2C1_CR1 |= I2C_CR1_SWRST;
    I2C1_CR1 &= ~I2C_CR1_SWRST;
    I2C1_CR2 = 8;                 /* FREQ = PCLK1 MHz */
    I2C1_CCR = 40;                /* 8MHz/(2*100kHz) */
    I2C1_TRISE = 9;               /* 1000ns/125ns+1 */
    I2C1_CR1 |= I2C_CR1_PE;
}
static int i2c_wait(uint32_t mask, int set)
{
    uint32_t t = millis();
    while (((I2C1_SR1 & mask) != 0) != set) {
        if (millis() - t > 20) return -1;
        if (I2C1_SR1 & I2C_SR1_AF) { I2C1_SR1 &= ~I2C_SR1_AF; return -1; }
    }
    return 0;
}
static int i2c_write(uint8_t addr, const uint8_t *buf, unsigned n)
{
    I2C1_CR1 |= I2C_CR1_START;
    if (i2c_wait(I2C_SR1_SB, 1)) return -1;
    I2C1_DR = addr << 1;
    if (i2c_wait(I2C_SR1_ADDR, 1)) return -1;
    (void)I2C1_SR2;
    for (unsigned i = 0; i < n; i++) {
        if (i2c_wait(I2C_SR1_TXE, 1)) return -1;
        I2C1_DR = buf[i];
    }
    if (i2c_wait(I2C_SR1_BTF, 1)) return -1;
    I2C1_CR1 |= I2C_CR1_STOP;
    return 0;
}
static int i2c_read(uint8_t addr, uint8_t reg, uint8_t *buf, unsigned n)
{
    I2C1_CR1 |= I2C_CR1_START;
    if (i2c_wait(I2C_SR1_SB, 1)) return -1;
    I2C1_DR = addr << 1;
    if (i2c_wait(I2C_SR1_ADDR, 1)) return -1;
    (void)I2C1_SR2;
    if (i2c_wait(I2C_SR1_TXE, 1)) return -1;
    I2C1_DR = reg;
    if (i2c_wait(I2C_SR1_BTF, 1)) return -1;
    I2C1_CR1 |= I2C_CR1_START;
    if (i2c_wait(I2C_SR1_SB, 1)) return -1;
    I2C1_DR = (addr << 1) | 1;
    if (i2c_wait(I2C_SR1_ADDR, 1)) return -1;
    if (n == 1) I2C1_CR1 &= ~I2C_CR1_ACK;
    else        I2C1_CR1 |= I2C_CR1_ACK;
    (void)I2C1_SR2;
    for (unsigned i = 0; i < n; i++) {
        if (i == n - 1) I2C1_CR1 &= ~I2C_CR1_ACK;
        if (i2c_wait(I2C_SR1_RXNE, 1)) return -1;
        buf[i] = (uint8_t)I2C1_DR;
    }
    I2C1_CR1 |= I2C_CR1_STOP;
    return 0;
}

/* ================= SC8815（0x74） ================= */
#define SC_ADDR      0x74
#define SC_REG_VSET  0x01
#define SC_REG_VSET2 0x02
#define SC_REG_ILIM  0x05
#define SC_REG_RATIO 0x08
#define SC_REG_CTRL0 0x09   /* bit7 EN_OTG */
#define SC_REG_CTRL1 0x0A   /* bit4 FB_SEL, bit2 DIS_OVP */
#define SC_REG_CTRL2 0x0B
static int sc_wr(uint8_t reg, uint8_t v) { uint8_t b[2] = {reg, v}; return i2c_write(SC_ADDR, b, 2); }
static int sc_rd(uint8_t reg, uint8_t *v) { return i2c_read(SC_ADDR, reg, v, 1); }

static int sc8815_configure(double vset, double ilim)
{
    int set, set2;
    vbus_code(vset, &set, &set2);
    if (sc_wr(SC_REG_RATIO, (uint8_t)IBUS_RATIO)) return -1;
    if (sc_wr(SC_REG_VSET, (uint8_t)set)) return -1;
    if (sc_wr(SC_REG_VSET2, (uint8_t)set2)) return -1;
    if (sc_wr(SC_REG_ILIM, (uint8_t)ibus_set_from_amp(ilim))) return -1;
    uint8_t c0 = 0, c1 = 0;
    if (sc_rd(SC_REG_CTRL0, &c0)) return -1;
    if (sc_rd(SC_REG_CTRL1, &c1)) return -1;
    c0 |= 0x80;                 /* EN_OTG=1 输出使能 */
    c1 &= ~(1u << 4);           /* FB_SEL=0 内部 DAC */
    c1 &= ~(1u << 2);           /* DIS_OVP=0 保留硬件 OVP */
    if (sc_wr(SC_REG_CTRL0, c0)) return -1;
    if (sc_wr(SC_REG_CTRL1, c1)) return -1;
    /* DIS_ShortFoldBack：位地址未取证，启动期不写（硬件默认折返=安全侧），见 open_items */
    return 0;
}

/* ================= INA226（0x40 入 / 0x41 出） ================= */
#define INA_REG_CFG   0x00
#define INA_REG_SHUNT 0x01
#define INA_REG_BUS   0x02
#define INA_REG_PWR   0x03
#define INA_REG_CUR   0x04
#define INA_REG_CAL   0x05
#define I_LSB_IN      0.001     /* 1mA：RS2=10mΩ，CAL=512 */
#define I_LSB_OUT     0.001     /* 1mA：RS1=5mΩ，CAL=1024 */
static int ina_init(uint8_t addr, double rs, double lsb)
{
    uint8_t b[3];
    uint16_t cal = ina226_cal(rs, lsb);
    b[0] = INA_REG_CAL; b[1] = cal >> 8; b[2] = cal & 0xFF;
    if (i2c_write(addr, b, 3)) return -1;
    b[0] = INA_REG_CFG; b[1] = 0x45; b[2] = 0xFF;  /* 平均16次、1.1ms conv、连续 shunt+bus */
    return i2c_write(addr, b, 3);
}
static double ina_bus(uint8_t addr)
{
    uint8_t b[2];
    if (i2c_read(addr, INA_REG_BUS, b, 2)) return -1.0;
    return ina226_bus(((uint16_t)b[0] << 8) | b[1]);
}
static double ina_cur(uint8_t addr, double lsb)
{
    uint8_t b[2];
    if (i2c_read(addr, INA_REG_CUR, b, 2)) return -1.0;
    return ina226_current((int16_t)(((uint16_t)b[0] << 8) | b[1]), lsb);
}

/* ================= NTC ADC1_IN4 ================= */
static void adc_init(void)
{
    RCC_APB2ENR |= RCC_APB2ENR_ADC1EN;
    RCC_CFGR = (RCC_CFGR & ~(0x3u << 14)) | (0x3u << 14);  /* ADCPRE=PCLK2/8=1MHz */
    ADC1_CR2 |= ADC_CR2_ADON;
    delay_ms(1);
    ADC1_CR2 |= ADC_CR2_RSTCAL;
    while (ADC1_CR2 & ADC_CR2_RSTCAL) {}
    ADC1_CR2 |= ADC_CR2_CAL;
    while (ADC1_CR2 & ADC_CR2_CAL) {}
    ADC1_SMPR2 |= (0x7u << 12);        /* ch4 239.5 cycles */
    ADC1_SQR3 = 4;                     /* SQ1 = channel 4 */
}
static double ntc_read_c(void)
{
    ADC1_CR2 |= ADC_CR2_ADON;          /* 二次 ADON 启动转换 */
    while (!(ADC1_SR & ADC_SR_EOC)) {}
    return ntc_temp_c(ntc_res((double)ADC1_DR));
}

/* ================= SSD1306（0x3C，128x64，页寻址） ================= */
#define OL_ADDR 0x3C
static int ol_cmd(uint8_t c) { uint8_t b[2] = {0x00, c}; return i2c_write(OL_ADDR, b, 2); }
static const uint8_t ol_init_seq[] = {
    0xAE, 0xD5, 0x80, 0xA8, 0x3F, 0xD3, 0x00, 0x40, 0x8D, 0x14,
    0x20, 0x02, 0xA1, 0xC8, 0xDA, 0x12, 0x81, 0xCF, 0xD9, 0xF1,
    0xDB, 0x40, 0xA4, 0xA6, 0xAF
};
static void ol_init(void)
{
    for (unsigned i = 0; i < sizeof(ol_init_seq); i++) ol_cmd(ol_init_seq[i]);
}
/* 6x8 字模：仅本工程显示所需字符 */
static const uint8_t FONT[][6] = {
    {0x00,0x00,0x00,0x00,0x00,0x00}, /* space */
    {0x3E,0x51,0x49,0x45,0x3E,0x00}, /* 0 */
    {0x00,0x42,0x7F,0x40,0x00,0x00}, /* 1 */
    {0x42,0x61,0x51,0x49,0x46,0x00}, /* 2 */
    {0x21,0x41,0x45,0x4B,0x31,0x00}, /* 3 */
    {0x18,0x14,0x12,0x7F,0x10,0x00}, /* 4 */
    {0x27,0x45,0x45,0x45,0x39,0x00}, /* 5 */
    {0x3C,0x4A,0x49,0x49,0x30,0x00}, /* 6 */
    {0x01,0x71,0x09,0x05,0x03,0x00}, /* 7 */
    {0x36,0x49,0x49,0x49,0x36,0x00}, /* 8 */
    {0x06,0x49,0x49,0x29,0x1E,0x00}, /* 9 */
    {0x7E,0x11,0x11,0x11,0x7E,0x00}, /* A */
    {0x7F,0x49,0x49,0x49,0x36,0x00}, /* B */
    {0x3E,0x41,0x41,0x41,0x22,0x00}, /* C */
    {0x7F,0x41,0x41,0x22,0x1C,0x00}, /* D */
    {0x7F,0x49,0x49,0x49,0x41,0x00}, /* E */
    {0x7F,0x09,0x09,0x09,0x01,0x00}, /* F */
    {0x3E,0x41,0x49,0x49,0x7A,0x00}, /* G */
    {0x7F,0x08,0x08,0x08,0x7F,0x00}, /* H */
    {0x00,0x41,0x7F,0x41,0x00,0x00}, /* I */
    {0x7F,0x08,0x14,0x22,0x41,0x00}, /* K */
    {0x7F,0x40,0x40,0x40,0x40,0x00}, /* L */
    {0x7F,0x02,0x0C,0x02,0x7F,0x00}, /* M */
    {0x7F,0x04,0x08,0x10,0x7F,0x00}, /* N */
    {0x3E,0x41,0x41,0x41,0x3E,0x00}, /* O */
    {0x7F,0x09,0x09,0x09,0x06,0x00}, /* P */
    {0x7F,0x20,0x10,0x08,0x7F,0x00}, /* R? 用 N 形替代 R 见下 */
    {0x46,0x49,0x49,0x49,0x31,0x00}, /* S */
    {0x01,0x01,0x7F,0x01,0x01,0x00}, /* T */
    {0x3F,0x40,0x40,0x40,0x3F,0x00}, /* U */
    {0x1F,0x20,0x40,0x20,0x1F,0x00}, /* V */
    {0x3F,0x40,0x38,0x40,0x3F,0x00}, /* W */
    {0x63,0x14,0x08,0x14,0x63,0x00}, /* X */
    {0x03,0x04,0x78,0x04,0x03,0x00}, /* Y */
    {0x00,0x60,0x60,0x00,0x00,0x00}, /* . */
    {0x08,0x08,0x08,0x08,0x08,0x00}, /* - */
    {0x00,0x66,0x66,0x00,0x00,0x00}, /* : */
    {0x02,0x01,0x51,0x09,0x06,0x00}, /* % */
    {0x7F,0x09,0x19,0x29,0x46,0x00}, /* R */
};
static int font_idx(char c)
{
    if (c == ' ') return 0;
    if (c >= '0' && c <= '9') return 1 + (c - '0');
    switch (c) {
    case 'A': return 10; case 'B': return 11; case 'C': return 12; case 'D': return 13;
    case 'E': return 14; case 'F': return 15; case 'G': return 16; case 'H': return 17;
    case 'I': return 18; case 'K': return 19; case 'L': return 20; case 'M': return 21;
    case 'N': return 22; case 'O': return 23; case 'P': return 24; case 'S': return 26;
    case 'T': return 27; case 'U': return 28; case 'V': return 29; case 'W': return 30;
    case 'X': return 31; case 'Y': return 32; case '.': return 33; case '-': return 34;
    case ':': return 35; case '%': return 36; case 'R': return 37;
    default: return 0;
    }
}
static void ol_page(uint8_t page, uint8_t col)
{
    ol_cmd(0xB0 | page); ol_cmd(0x00 | (col & 0xF)); ol_cmd(0x10 | (col >> 4));
}
static void ol_text(uint8_t page, const char *s)
{
    ol_page(page, 0);
    uint8_t buf[128]; unsigned n = 0;
    for (; *s && n < 126; s++) {
        const uint8_t *g = FONT[font_idx(*s)];
        for (int i = 0; i < 6; i++) buf[n++] = g[i];
        buf[n++] = 0x00;
    }
    while (n < 128) buf[n++] = 0x00;
    uint8_t hdr[2] = {0x40, 0};
    (void)hdr;
    /* 数据写：控制字节 0x40 后跟 128 字节，分两次 64 字节以避缓冲上限 */
    for (unsigned off = 0; off < 128; off += 64) {
        uint8_t pkt[65]; pkt[0] = 0x40;
        for (int i = 0; i < 64; i++) pkt[1 + i] = buf[off + i];
        i2c_write(OL_ADDR, pkt, 65);
    }
}

/* ================= 设定掉电保存（FLASH 末页） ================= */
typedef struct { uint32_t magic; float vset; float ilim; uint32_t crc; } save_t;
#define SAVE_MAGIC 0x57464731u  /* "WFG1" */
static uint32_t save_crc(const save_t *s)
{
    uint32_t h = 2166136261u;
    const uint8_t *p = (const uint8_t *)s;
    for (unsigned i = 0; i < 12; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}
static void flash_unlock(void)
{
    FLASH_KEYR = 0x45670123u; FLASH_KEYR = 0xCDEF89ABu;
}
static void save_write(float v, float i)
{
    save_t s = {SAVE_MAGIC, v, i, 0};
    s.crc = save_crc(&s);
    flash_unlock();
    while (FLASH_SR & FLASH_SR_BSY) {}
    FLASH_CR |= FLASH_CR_PER; FLASH_AR = FLASH_SAVE_ADDR; FLASH_CR |= FLASH_CR_STRT;
    while (FLASH_SR & FLASH_SR_BSY) {}
    FLASH_CR &= ~FLASH_CR_PER;
    FLASH_CR |= FLASH_CR_PG;
    const uint16_t *p = (const uint16_t *)&s;
    for (unsigned k = 0; k < sizeof(s) / 2; k++) {
        *((volatile uint16_t *)(FLASH_SAVE_ADDR + 2 * k)) = p[k];
        while (FLASH_SR & FLASH_SR_BSY) {}
    }
    FLASH_CR &= ~FLASH_CR_PG;
    FLASH_CR |= FLASH_CR_LOCK;
}
static int save_read(float *v, float *i)
{
    const save_t *s = (const save_t *)FLASH_SAVE_ADDR;
    if (s->magic != SAVE_MAGIC) return -1;
    save_t t = *s; uint32_t c = t.crc; t.crc = 0;
    if (save_crc(&t) != c) return -1;
    *v = s->vset; *i = s->ilim;
    return 0;
}

/* ================= 按键状态机 ================= */
typedef enum { ITEM_NONE = 0, ITEM_V, ITEM_I } set_item_t;
typedef struct {
    set_item_t item;
    double vset, ilim;
    uint32_t down_ms[4];
    uint32_t last_rep[4];
    int stable[4];
} keys_t;
static void keys_tick(keys_t *k, uint32_t now, int *ev)
{
    /* ev: 0=无 1=SET 2=UP 3=DOWN 4=OK；消抖 20ms，长按 500ms 后 10Hz */
    for (int i = 0; i < 4; i++) {
        int raw = key_raw(i);
        if (raw && !k->stable[i]) {
            if (k->down_ms[i] == 0) k->down_ms[i] = now;
            else if (now - k->down_ms[i] >= 20) {
                k->stable[i] = 1; k->last_rep[i] = now;
                *ev = i + 1;
            }
        } else if (!raw && k->stable[i]) {
            k->stable[i] = 0; k->down_ms[i] = 0;
        } else if (!raw) k->down_ms[i] = 0;
        if (k->stable[i] && (i == 1 || i == 2)) {
            uint32_t held = now - k->down_ms[i];
            uint32_t period = held > 500 ? 100 : 0xFFFFFFFFu;
            if (period != 0xFFFFFFFFu && now - k->last_rep[i] >= period) {
                k->last_rep[i] = now; *ev = i + 1;
            }
        }
    }
}
static void keys_apply(keys_t *k, int ev, int *commit)
{
    *commit = 0;
    switch (ev) {
    case 1: k->item = (k->item == ITEM_NONE) ? ITEM_V : (k->item == ITEM_V ? ITEM_I : ITEM_NONE); break;
    case 2:
        if (k->item == ITEM_V) k->vset = clamp_v(k->vset + STEP_V);
        if (k->item == ITEM_I) k->ilim = clamp_i(k->ilim + STEP_I);
        break;
    case 3:
        if (k->item == ITEM_V) k->vset = clamp_v(k->vset - STEP_V);
        if (k->item == ITEM_I) k->ilim = clamp_i(k->ilim - STEP_I);
        break;
    case 4: *commit = (k->item != ITEM_NONE); k->item = ITEM_NONE; break;
    default: break;
    }
}

/* ================= 监督保护状态机 ================= */
typedef enum { ST_RUN = 0, ST_FAULT, ST_RETRY } prot_state_t;
typedef struct {
    prot_state_t st;
    uint32_t t_ocp, t_scp, t_fault;
    int code;                 /* 1 OCP 2 OVP 3 SCP 4 OTP */
    double vset, ilim;
} prot_t;
static void prot_tick(prot_t *p, uint32_t now, double vin, double vout,
                      double iout, double temp)
{
    (void)vin;
    if (p->st == ST_RUN) {
        int f = 0;
        if (prot_ovp(vout, p->vset)) f = 2;
        else if (prot_otp_on(temp)) f = 4;
        else if (prot_scp(vout, p->vset, iout, p->ilim)) {
            if (!p->t_scp) p->t_scp = now;
            else if (now - p->t_scp >= SCP_MS) f = 3;
        } else p->t_scp = 0;
        if (!f && prot_ocp(iout, p->ilim)) {
            if (!p->t_ocp) p->t_ocp = now;
            else if (now - p->t_ocp >= OCP_MS) f = 1;
        } else if (!f) p->t_ocp = 0;
        if (f) {
            p->code = f; p->st = ST_FAULT; p->t_fault = now;
            ce_set(0);                       /* /CE 高关断（同时禁 I2C） */
        }
    } else if (p->st == ST_FAULT) {
        /* hiccup：故障消除（OTP 需 <=70C）且停 1s 后重试 */
        int clear = !prot_ovp(vout, p->vset) && !prot_ocp(iout, p->ilim)
                    && !prot_scp(vout, p->vset, iout, p->ilim);
        if (p->code == 4) clear = prot_otp_off(temp);
        if (clear && now - p->t_fault >= 1000) { p->st = ST_RETRY; }
    } else {  /* ST_RETRY：先拉低 /CE 再重配（/CE 高期间 I2C 被禁） */
        ce_set(1);
        delay_ms(2);
        if (sc8815_configure(p->vset, p->ilim) == 0) {
            p->st = ST_RUN; p->code = 0; p->t_ocp = p->t_scp = 0;
        } else {
            ce_set(0); p->st = ST_FAULT; p->t_fault = now;
        }
    }
}

/* ================= 显示 ================= */
static void fmt_fix(char *out, double v, int dec)
{
    if (v < 0) v = 0;
    int scale = dec == 1 ? 10 : (dec == 2 ? 100 : 1);
    int n = (int)(v * scale + 0.5);
    int ip = n / scale, fp = n % scale;
    char tmp[16]; int k = 0;
    if (ip == 0) tmp[k++] = '0';
    while (ip) { tmp[k++] = '0' + ip % 10; ip /= 10; }
    int o = 0;
    while (k) out[o++] = tmp[--k];
    if (dec) {
        out[o++] = '.';
        int d = dec;
        char fbuf[4]; int f = fp;
        for (int i = 0; i < d; i++) { fbuf[d - 1 - i] = '0' + f % 10; f /= 10; }
        for (int i = 0; i < d; i++) out[o++] = fbuf[i];
    }
    out[o] = 0;
}
static void ui_render(const keys_t *k, double vin, double vout, double iout,
                      double pout, double eff, work_mode_t m, const prot_t *p)
{
    char l[24];
    (void)l;
    char line[24];
    /* 行0 VIN */
    { char a[12]; fmt_fix(a, vin, 2); line[0]='V';line[1]='I';line[2]='N';line[3]=' ';
      int o=4; for(const char*s=a;*s;)line[o++]=*s++; line[o]='V';line[o+1]=0; ol_text(0,line); }
    { char a[12]; fmt_fix(a, vout, 2); line[0]='V';line[1]='O';line[2]='U';line[3]='T';line[4]=' ';
      int o=5; for(const char*s=a;*s;)line[o++]=*s++; line[o]='V';line[o+1]=0; ol_text(1,line); }
    { char a[12]; fmt_fix(a, iout, 2); line[0]='I';line[1]='O';line[2]='U';line[3]='T';line[4]=' ';
      int o=5; for(const char*s=a;*s;)line[o++]=*s++; line[o]='A';line[o+1]=0; ol_text(2,line); }
    { char a[12]; fmt_fix(a, pout, 1); line[0]='P';line[1]='O';line[2]='U';line[3]='T';line[4]=' ';
      int o=5; for(const char*s=a;*s;)line[o++]=*s++; line[o]='W';line[o+1]=0; ol_text(3,line); }
    { char a[12]; fmt_fix(a, eff*100.0, 1); line[0]='E';line[1]='F';line[2]='F';line[3]=' ';
      int o=4; for(const char*s=a;*s;)line[o++]=*s++; line[o]='%';line[o+1]=0; ol_text(4,line); }
    ol_text(5, m == MODE_BUCK ? "MODE BUCK" : (m == MODE_BOOST ? "MODE BOOST" : "MODE TRANS"));
    { char a[12]; fmt_fix(a, k->ilim, 1); line[0]='I';line[1]='L';line[2]='I';line[3]='M';line[4]=' ';
      int o=5; for(const char*s=a;*s;)line[o++]=*s++; line[o]='A';line[o+1]=0;
      if (k->item == ITEM_I) { line[o++]=' '; line[o++]='S'; line[o++]='E'; line[o++]='T'; }
      line[o]=0; ol_text(6,line); }
    if (p->st != ST_RUN) {
        ol_text(7, p->code == 1 ? "FAULT OCP" : p->code == 2 ? "FAULT OVP"
                 : p->code == 3 ? "FAULT SCP" : "FAULT OTP");
    } else if (k->item == ITEM_V) {
        char a[12]; fmt_fix(a, k->vset, 1);
        line[0]='V';line[1]='S';line[2]='E';line[3]='T';line[4]=' ';
        int o=5; for(const char*s=a;*s;)line[o++]=*s++; line[o]='V';line[o+1]=0;
        ol_text(7, line);
    } else ol_text(7, "RUN");
    (void)l;
}

/* ================= 主程序 ================= */
int main(void)
{
    clock_init();
    gpio_init();
    ce_set(0);                      /* 启动期间关断，安全 0V */
    i2c_init();
    adc_init();
    ina_init(0x40, RS2_OHM, I_LSB_IN);
    ina_init(0x41, RS1_OHM, I_LSB_OUT);
    ol_init();
    ol_text(0, "WISHFORGE");
    ol_text(1, "BUCK-BOOST");

    keys_t k = {ITEM_NONE, 5.0, 2.0, {0,0,0,0}, {0,0,0,0}, {0,0,0,0}};
    float sv, si;
    if (save_read(&sv, &si) == 0) { k.vset = clamp_v(sv); k.ilim = clamp_i(si); }

    ce_set(1);                      /* /CE 低使能 I2C */
    delay_ms(2);
    if (sc8815_configure(k.vset, k.ilim) != 0) {
        ol_text(2, "SC8815 NACK");
        ce_set(0);
        for (;;) {}                 /* 配置失败：保持关断，人工介入 */
    }
    prot_t p = {ST_RUN, 0, 0, 0, 0, k.vset, k.ilim};

    uint32_t t_sense = 0, t_ui = 0;
    double vin = 0, vout = 0, iout = 0, iin = 0, temp = 25;
    for (;;) {
        uint32_t now = millis();
        int ev = 0, commit = 0;
        keys_tick(&k, now, &ev);
        if (ev) {
            keys_apply(&k, ev, &commit);
            if (commit) {
                save_write((float)k.vset, (float)k.ilim);
                p.vset = k.vset; p.ilim = k.ilim;
                if (p.st == ST_RUN) sc8815_configure(k.vset, k.ilim);
            }
        }
        if (now - t_sense >= 100) {
            t_sense = now;
            vin = ina_bus(0x40);
            iin = ina_cur(0x40, I_LSB_IN);
            vout = ina_bus(0x41);
            iout = ina_cur(0x41, I_LSB_OUT);
            temp = ntc_read_c();
            if (vin < 0) vin = 0; if (iin < 0) iin = 0;
            if (vout < 0) vout = 0; if (iout < 0) iout = 0;
        }
        prot_tick(&p, now, vin, vout, iout, temp);
        if (now - t_ui >= 200) {
            t_ui = now;
            double pout = vout * iout;
            ui_render(&k, vin, vout, iout, pout, efficiency(pout, vin, iin),
                      mode_decide(vin, k.vset), &p);
        }
    }
}