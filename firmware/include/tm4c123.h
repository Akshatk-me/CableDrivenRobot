/* Minimal TM4C123GH6PM register map -- only what this firmware touches.
   Datasheet section numbers in comments. No TivaWare: it needs a TI login,
   which makes the build non-reproducible on NixOS. */
#ifndef TM4C123_H
#define TM4C123_H
#include <stdint.h>
#include <stdbool.h>

#define REG(a) (*(volatile uint32_t *)(a))

/* System control (ds 5.5) */
#define SYSCTL_RCGCGPIO REG(0x400FE608)
#define SYSCTL_PRGPIO   REG(0x400FEA08)
#define SYSCTL_RCC      REG(0x400FE060)
#define SYSCTL_RCC2     REG(0x400FE070)
#define SYSCTL_RIS      REG(0x400FE050)

/* GPIO, AHB apertures off, so these are the APB bases (ds 10.1) */
#define GPIOA 0x40004000u
#define GPIOB 0x40005000u
#define GPIOC 0x40006000u
#define GPIOD 0x40007000u
#define GPIOE 0x40024000u
#define GPIOF 0x40025000u
/* DATA is bit-masked: the address bits [9:2] are the mask, so writing through
   port+(mask<<2) touches only those pins and needs no read-modify-write. */
#define GPIO_DATA(p, mask) REG((p) + ((mask) << 2))
#define GPIO_DIR(p)   REG((p) + 0x400)
#define GPIO_AFSEL(p) REG((p) + 0x420)
#define GPIO_DR8R(p)  REG((p) + 0x508)
#define GPIO_PUR(p)   REG((p) + 0x510)
#define GPIO_DEN(p)   REG((p) + 0x51C)
#define GPIO_LOCK(p)  REG((p) + 0x520)
#define GPIO_CR(p)    REG((p) + 0x524)
#define GPIO_AMSEL(p) REG((p) + 0x528)
#define GPIO_PCTL(p)  REG((p) + 0x52C)
#define GPIO_LOCK_KEY 0x4C4F434Bu

/* Cortex-M4 SysTick (ds 3.1.2) and FPU */
#define STCTRL    REG(0xE000E010)
#define STRELOAD  REG(0xE000E014)
#define STCURRENT REG(0xE000E018)
#define SHPR3     REG(0xE000ED20)   /* SysTick priority in bits 31:29 */
#define CPAC      REG(0xE000ED88)

static inline void enable_irq(void)  { __asm volatile ("cpsie i"); }
static inline void disable_irq(void) { __asm volatile ("cpsid i"); }

extern volatile uint32_t g_cpu_hz;   /* 16 MHz PIOSC at reset, 80 MHz after clock_init_80mhz() */
bool clock_init_80mhz(void);   /* false => PLL did not lock, running at PIOSC_HZ */
void gpio_enable_port(uint32_t port);
void delay_ms(uint32_t ms);
void delay_us(uint32_t us);   /* DWT cycle counter: immune to debug reads */

/* Data Watchpoint and Trace -- a free-running 32-bit cycle counter. */
#define DEMCR      REG(0xE000EDFC)
#define DWT_CTRL   REG(0xE0001000)
#define DWT_CYCCNT REG(0xE0001004)

#define F_CPU_HZ  80000000u
#define PIOSC_HZ  16000000u
#endif
