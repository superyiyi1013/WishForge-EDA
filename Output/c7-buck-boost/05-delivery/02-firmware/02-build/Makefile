# Makefile — arm-none-eabi-gcc 裸机构建（本机未安装工具链，构建命令未执行）
# 用法：make CROSS=arm-none-eabi-  （需 gcc-arm-none-eabi >= 10）
CROSS ?= arm-none-eabi-
CC = $(CROSS)gcc
OBJCOPY = $(CROSS)objcopy
CFLAGS = -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -std=c11 -ffunction-sections -fdata-sections -I../01-src
LDFLAGS = -mcpu=cortex-m3 -mthumb -T stm32f103c8.ld -Wl,--gc-sections -nostartfiles -lm -lc -lnosys

SRC = ../01-src/firmware.c ../01-src/startup.c
OUT = wishforge-firmware

all: $(OUT).bin

$(OUT).elf: $(SRC) ../01-src/calc.h ../01-src/stm32f103_regs.h stm32f103c8.ld
	$(CC) $(CFLAGS) $(SRC) $(LDFLAGS) -o $@

$(OUT).bin: $(OUT).elf
	$(OBJCOPY) -O binary $< $@

# 宿主逻辑自测（任意 gcc/clang，验证 calc.h 契约核；本机无编译器，未执行）
host_test: ../03-tests/host_test.c ../01-src/calc.h
	$(CC) -std=c11 -Wall -Wextra -I../01-src ../03-tests/host_test.c -lm -o host_test
	./host_test

clean:
	rm -f $(OUT).elf $(OUT).bin host_test
.PHONY: all clean host_test