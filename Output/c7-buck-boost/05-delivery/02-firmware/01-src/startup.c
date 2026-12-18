/* startup.c — 最小启动文件：向量表 + Reset_Handler（无 CMSIS 依赖） */
#include <stdint.h>
extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss;
extern int main(void);
void Reset_Handler(void);
void Default_Handler(void);
void SysTick_Handler(void);

void Reset_Handler(void)
{
    uint32_t *src = &_sidata, *dst = &_sdata;
    while (dst < &_edata) *dst++ = *src++;
    for (dst = &_sbss; dst < &_ebss; dst++) *dst = 0;
    main();
    for (;;) {}
}
void Default_Handler(void) { for (;;) {} }

__attribute__((section(".isr_vector"), used))
void (*const vectors[])(void) = {
    (void (*)(void))0x20005000,   /* 初始 MSP = 20K SRAM 顶 */
    Reset_Handler,
    Default_Handler,              /* NMI */
    Default_Handler,              /* HardFault */
    Default_Handler,              /* MemManage */
    Default_Handler,              /* BusFault */
    Default_Handler,              /* UsageFault */
    0, 0, 0, 0,
    Default_Handler,              /* SVC */
    Default_Handler,              /* DebugMon */
    0,
    Default_Handler,              /* PendSV */
    SysTick_Handler,              /* SysTick */
};