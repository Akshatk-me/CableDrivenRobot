#include "tm4c123.h"

volatile uint32_t g_cpu_hz = 16000000u;   /* PIOSC, the reset default */

/* 16 MHz crystal -> PLL 400 MHz -> /5 = 80 MHz. The LaunchPad has the crystal
   fitted (Y2). Sequence is the one in ds 5.2.5.2. */
void clock_init_80mhz(void)
{
    SYSCTL_RCC2 |= 0x80000000;                          /* use RCC2 */
    SYSCTL_RCC2 |= 0x00000800;                          /* bypass PLL while configuring */
    SYSCTL_RCC   = (SYSCTL_RCC & ~0x000007C0) | 0x540;  /* XTAL = 16 MHz */
    SYSCTL_RCC2 &= ~0x00000070;                         /* oscillator source = main */
    SYSCTL_RCC2 &= ~0x00002000;                         /* power up the PLL */
    SYSCTL_RCC2 |= 0x40000000;                          /* DIV400: divisor applies to 400 MHz */
    SYSCTL_RCC2  = (SYSCTL_RCC2 & ~0x1FC00000) | (4u << 22);  /* /5 -> 80 MHz */
    while ((SYSCTL_RIS & 0x00000040) == 0) { }          /* wait for PLL lock */
    SYSCTL_RCC2 &= ~0x00000800;                         /* stop bypassing */
    g_cpu_hz = F_CPU_HZ;
}

void gpio_enable_port(uint32_t port)
{
    uint32_t bit = 0;
    switch (port) {
        case GPIOA: bit = 1u << 0; break;
        case GPIOB: bit = 1u << 1; break;
        case GPIOC: bit = 1u << 2; break;
        case GPIOD: bit = 1u << 3; break;
        case GPIOE: bit = 1u << 4; break;
        case GPIOF: bit = 1u << 5; break;
        default: return;
    }
    SYSCTL_RCGCGPIO |= bit;
    while ((SYSCTL_PRGPIO & bit) == 0) { }   /* must wait, or the next write is lost */
}

/* Busy-wait. Only used by the blink demo and for driver wake-up delays. */
void delay_ms(uint32_t ms)
{
    while (ms--) {
        volatile uint32_t n = g_cpu_hz / 1000u / 6u;   /* ~6 cycles per loop */
        while (n--) { __asm volatile ("nop"); }
    }
}
