/* stm32f103c8.ld — 64K Flash / 20K SRAM；末页 1K 留给设定保存（固件不链接进去） */
MEMORY
{
  FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 63K
  RAM (rwx)  : ORIGIN = 0x20000000, LENGTH = 20K
}
ENTRY(Reset_Handler)
SECTIONS
{
  .isr_vector : { KEEP(*(.isr_vector)) } > FLASH
  .text : { *(.text*) *(.rodata*) } > FLASH
  .data : { _sdata = .; *(.data*) _edata = .; } > RAM AT > FLASH
  _sidata = LOADADDR(.data);
  .bss : { _sbss = .; *(.bss*) *(COMMON) _ebss = .; } > RAM
}