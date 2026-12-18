/* stm32f103_regs.h — STM32F103C8T6 寄存器级定义（仅本工程用到的外设）
 * 地址与位域来源：ST RM0008 Rev 21（参考手册），非 HAL/CubeMX 生成。
 * 时钟策略：HSI 8MHz 直跑（不启 PLL），PCLK1=PCLK2=8MHz；I2C 100kHz、ADC 12MHz/6=1.33MHz? 见 ADC PRE。
 */
#ifndef STM32F103_REGS_H
#define STM32F103_REGS_H
#include <stdint.h>

#define REG32(a) (*(volatile uint32_t *)(a))

/* RCC */
#define RCC_CR        REG32(0x40021000)
#define RCC_CFGR      REG32(0x40021004)
#define RCC_APB2ENR   REG32(0x40021018)
#define RCC_APB1ENR   REG32(0x4002101C)
#define RCC_APB2ENR_AFIOEN   (1u << 0)
#define RCC_APB2ENR_IOPAEN   (1u << 2)
#define RCC_APB2ENR_IOPBEN   (1u << 3)
#define RCC_APB2ENR_ADC1EN   (1u << 9)
#define RCC_APB1ENR_I2C1EN   (1u << 21)

/* GPIO */
#define GPIOA_CRL     REG32(0x40010800)
#define GPIOA_CRH     REG32(0x40010804)
#define GPIOA_IDR     REG32(0x40010808)
#define GPIOA_ODR     REG32(0x4001080C)
#define GPIOA_BSRR    REG32(0x40010810)
#define GPIOB_CRL     REG32(0x40010C00)
#define GPIOB_CRH     REG32(0x40010C04)
#define GPIOB_IDR     REG32(0x40010C08)
#define GPIOB_ODR     REG32(0x40010C0C)
#define GPIOB_BSRR    REG32(0x40010C10)

/* AFIO */
#define AFIO_EVCR     REG32(0x40010000)
#define AFIO_MAPR     REG32(0x40010004)

/* I2C1 */
#define I2C1_CR1      REG32(0x40005400)
#define I2C1_CR2      REG32(0x40005404)
#define I2C1_OAR1     REG32(0x40005408)
#define I2C1_DR       REG32(0x40005410)
#define I2C1_SR1      REG32(0x40005414)
#define I2C1_SR2      REG32(0x40005418)
#define I2C1_CCR      REG32(0x4000541C)
#define I2C1_TRISE    REG32(0x40005420)
#define I2C_CR1_PE    (1u << 0)
#define I2C_CR1_START (1u << 8)
#define I2C_CR1_STOP  (1u << 9)
#define I2C_CR1_ACK   (1u << 10)
#define I2C_CR1_SWRST (1u << 15)
#define I2C_SR1_SB    (1u << 0)
#define I2C_SR1_ADDR  (1u << 1)
#define I2C_SR1_BTF   (1u << 2)
#define I2C_SR1_RXNE  (1u << 6)
#define I2C_SR1_TXE   (1u << 7)
#define I2C_SR1_AF    (1u << 10)

/* ADC1 */
#define ADC1_SR       REG32(0x40012400)
#define ADC1_CR1      REG32(0x40012404)
#define ADC1_CR2      REG32(0x40012408)
#define ADC1_SMPR2    REG32(0x40012410)
#define ADC1_SQR3     REG32(0x40012434)
#define ADC1_DR       REG32(0x4001244C)
#define ADC_CR2_ADON  (1u << 0)
#define ADC_CR2_CAL   (1u << 2)
#define ADC_CR2_RSTCAL (1u << 3)
#define ADC_SR_EOC    (1u << 1)

/* SysTick */
#define SYST_CSR      REG32(0xE000E010)
#define SYST_RVR      REG32(0xE000E014)
#define SYST_CVR      REG32(0xE000E018)

/* FLASH（设定掉电保存，中密度 1K/页，末页 0x0800FC00） */
#define FLASH_ACR     REG32(0x40022000)
#define FLASH_KEYR    REG32(0x40022004)
#define FLASH_CR      REG32(0x40022010)
#define FLASH_SR      REG32(0x4002200C)
#define FLASH_AR      REG32(0x40022014)
#define FLASH_CR_PG   (1u << 0)
#define FLASH_CR_PER  (1u << 1)
#define FLASH_CR_STRT (1u << 6)
#define FLASH_CR_LOCK (1u << 7)
#define FLASH_SR_BSY  (1u << 0)
#define FLASH_SAVE_ADDR 0x0800FC00u

static inline void gpio_cfg(volatile uint32_t *cr, unsigned pin, uint32_t mode4)
{
    unsigned sh = (pin % 8) * 4;
    *cr = (*cr & ~(0xFu << sh)) | (mode4 << sh);
}
#endif