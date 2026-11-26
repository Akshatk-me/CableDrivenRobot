/* One stepper, nothing else.
 *
 *   DIR  = PB5        STEP = PB0        (axis 1)
 *   PD0 driven high, PD1 driven low  -- in case ENBL / M2 / RST / SLP are
 *                                       strapped to them rather than to the
 *                                       board's own 3.3 V and GND terminals
 *
 * No UART, no SysTick interrupt, no planner, no inverse kinematics, no host.
 * Runs on the 16 MHz internal oscillator: the PLL is not touched, so there is
 * nothing here that can fail before the motor moves.
 *
 * Behaviour: half a turn one way, pause, half a turn back, pause, forever.
 * The green LED toggles at every direction change. That is the key diagnostic
 * --  LED blinking and shaft still means the MCU is fine and the problem is
 * downstream (Vref, VMOT, coil pairing, a wire); no LED means the board is
 * not running this program at all.
 *
 *   just flash onemotor
 */
#include "tm4c123.h"

#define STEP_PIN  (1u << 0)      /* PB0 */
#define DIR_PIN   (1u << 5)      /* PB5 */
#define AUX_HIGH  (1u << 0)      /* PD0 */
#define AUX_LOW   (1u << 1)      /* PD1 */
#define LED_GRN   (1u << 3)      /* PF3 */

#define MICROSTEPS_PER_REV 3200  /* 200 full steps x 1/16 */
#define STEPS_PER_BURST    (MICROSTEPS_PER_REV / 2)
#define STEP_PERIOD_US     5000u /* 200 steps/s. In FULL-STEP mode (M2 left low)
                                  * that is 1 rev/s with maximum torque per
                                  * step -- the easiest case for a motor to
                                  * actually turn during bring-up. */
#define PULSE_HIGH_US      5u    /* DRV8825 needs >= 1.9 us */

/* SysTick as a polled one-shot. No interrupt, no handler, nothing to go wrong. */
static void delay_us(uint32_t us)
{
    STCTRL = 0;
    STRELOAD = (g_cpu_hz / 1000000u) * us - 1u;
    STCURRENT = 0;
    STCTRL = 0x05;                          /* enable, core clock, no interrupt */
    while ((STCTRL & 0x00010000u) == 0) { } /* COUNTFLAG */
    STCTRL = 0;
}

static void out(uint32_t port, uint32_t bit)
{
    gpio_enable_port(port);
    GPIO_AMSEL(port) &= ~bit;
    GPIO_AFSEL(port) &= ~bit;
    GPIO_DIR(port)   |=  bit;
    GPIO_DEN(port)   |=  bit;
}

int main(void)
{
    out(GPIOB, STEP_PIN | DIR_PIN);
    out(GPIOD, AUX_HIGH | AUX_LOW);
    out(GPIOF, LED_GRN);

    GPIO_DATA(GPIOD, AUX_HIGH) = AUX_HIGH;   /* 3.3 V for M2 / RST / SLP */
    GPIO_DATA(GPIOD, AUX_LOW)  = 0;          /* 0 V for ENBL             */
    GPIO_DATA(GPIOB, STEP_PIN) = 0;

    int dir = 0;
    for (;;) {
        dir = !dir;
        GPIO_DATA(GPIOB, DIR_PIN) = dir ? DIR_PIN : 0;
        GPIO_DATA(GPIOF, LED_GRN) = dir ? LED_GRN : 0;
        delay_us(5000);                      /* DIR settle: spec is 650 ns */

        for (int i = 0; i < STEPS_PER_BURST; i++) {
            GPIO_DATA(GPIOB, STEP_PIN) = STEP_PIN;
            delay_us(PULSE_HIGH_US);
            GPIO_DATA(GPIOB, STEP_PIN) = 0;
            delay_us(STEP_PERIOD_US - PULSE_HIGH_US);
        }
        delay_ms(1000);
    }
}
