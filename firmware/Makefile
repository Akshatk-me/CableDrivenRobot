# TM4C123GH6PM firmware. Bare metal, no TivaWare.
#   nix develop .#firmware
#   make blink && make flash-blink
#   make steppers && make flash-steppers
TARGETS   := blink steppers control onemotor pintest calib
CROSS     := arm-none-eabi-
CC        := $(CROSS)gcc
OBJCOPY   := $(CROSS)objcopy
SIZE      := $(CROSS)size

CPU       := -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
CFLAGS    := $(CPU) -O2 -g3 -std=c11 -Wall -Wextra -Werror \
             -ffunction-sections -fdata-sections -Iinclude
LDFLAGS    = $(CPU) -T tm4c123gh6pm.ld -nostartfiles -Wl,--gc-sections \
             -specs=nano.specs -Wl,-Map=$(@:.elf=.map)

# Headers are listed explicitly: without this, editing a #define in a header
# leaves a stale .elf and you flash code you did not just change.
HEADERS   := $(wildcard include/*.h)
COMMON    := src/startup.c src/sysclk.c
SRC_blink    := $(COMMON) src/blink.c
SRC_steppers := $(COMMON) src/steppers.c src/cable.c src/main_steppers.c
SRC_control  := $(COMMON) src/steppers.c src/cable.c src/geom.c src/planner.c src/uart.c src/main_control.c
SRC_onemotor := $(COMMON) src/onemotor.c
SRC_pintest  := $(COMMON) src/pintest.c
SRC_calib    := $(COMMON) src/calib.c

all: $(TARGETS)

define build_rule
$(1): build/$(1).bin
build/$(1).elf: $$(SRC_$(1)) $$(HEADERS) tm4c123gh6pm.ld | build
	$$(CC) $$(CFLAGS) $$(SRC_$(1)) -o $$@ $$(LDFLAGS) -lm
	@$$(SIZE) $$@
build/$(1).bin: build/$(1).elf
	$$(OBJCOPY) -O binary $$< $$@
flash-$(1): build/$(1).bin
	lm4flash $$<
endef
$(foreach t,$(TARGETS),$(eval $(call build_rule,$(t))))

build:
	@mkdir -p build

# Fallback if lm4flash cannot see the ICDI (check the udev rule in README first)
openocd:
	openocd -f board/ek-tm4c123gxl.cfg

clean:
	rm -rf build

.PHONY: all clean openocd $(TARGETS) $(addprefix flash-,$(TARGETS))
