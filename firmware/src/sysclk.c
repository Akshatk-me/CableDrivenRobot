#include "tm4c123.h"

volatile uint32_t g_cpu_hz = 16000000u;   /* PIOSC, the reset default */

/* 16 MHz crystal -> PLL 400 MHz -> /5 = 80 MHz. The LaunchPad has the crystal
   fitted (Y2). Sequence is the one in ds 5.2.5.2. */
/* 16 MHz crystal -> PLL 400 MHz -> /5 = 80 MHz. Sequence is ds 5.2.5.2.
 *
 * The wait for PLL lock is bounded. It used to be `while (!locked) {}`, and
 * when the crystal stopped oscillating the firmware hung there forever --
 * no UART, no LED, no telemetry, a board that looked completely dead while
 * the debugger could still halt it. A control board should degrade, not
 * vanish: if the PLL does not lock we stay on the 16 MHz internal oscillator
 * and say so through g_cpu_hz, which every timing calculation reads.
 */
bool clock_init_80mhz(void)
{
    SYSCTL_RCC2 |= 0x80000000;                          /* use RCC2 */
    SYSCTL_RCC2 |= 0x00000800;                          /* bypass PLL while configuring */
    SYSCTL_RCC   = (SYSCTL_RCC & ~0x000007C0) | 0x540;  /* XTAL = 16 MHz */
    SYSCTL_RCC2 &= ~0x00000070;                         /* oscillator source = main */
    SYSCTL_RCC2 &= ~0x00002000;                         /* power up the PLL */
    SYSCTL_RCC2 |= 0x40000000;                          /* DIV400 */
    SYSCTL_RCC2  = (SYSCTL_RCC2 & ~0x1FC00000) | (4u << 22);  /* /5 -> 80 MHz */

    for (uint32_t spin = 0; spin < 2000000u; spin++) {
        if (SYSCTL_RIS & 0x00000040) {                  /* PLLLRIS: locked */
            SYSCTL_RCC2 &= ~0x00000800;                 /* stop bypassing */
            g_cpu_hz = F_CPU_HZ;
            return true;
        }
    }
    /* No lock. Hand the clock back to the internal oscillator and carry on. */
    SYSCTL_RCC2 |= 0x00000800;                          /* keep the PLL bypassed */
    SYSCTL_RCC2 |= 0x00002000;                          /* power it down again   */
    SYSCTL_RCC2 &= ~0x00000070;
    g_cpu_hz = PIOSC_HZ;
    return false;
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

/* Microsecond delay off the DWT cycle counter.
 *
 * This used to poll SysTick's COUNTFLAG, which is cleared by ANY read of
 * STCTRL -- including a debugger glancing at it. That cost an evening: a
 * probe read while the firmware sat in this loop made it wait forever, and
 * the symptom was a motor stopping mid-move with an LED frozen on. CYCCNT
 * just counts, and nothing clears it.
 */
void delay_us(uint32_t us)
{
    DEMCR    |= (1u << 24);          /* TRCENA */
    DWT_CTRL |= 1u;                  /* CYCCNTENA */
    uint32_t start = DWT_CYCCNT;
    uint32_t want  = (g_cpu_hz / 1000000u) * us;
    while ((uint32_t)(DWT_CYCCNT - start) < want) { }   /* wraps correctly */
}

/* Busy-wait. Only used by the blink demo and for driver wake-up delays. */
void delay_ms(uint32_t ms)
{
    while (ms--) {
        volatile uint32_t n = g_cpu_hz / 1000u / 6u;   /* ~6 cycles per loop */
        while (n--) { __asm volatile ("nop"); }
    }
}
