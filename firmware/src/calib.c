/* Axis identification and direction calibration.
 *
 * Cycles through the four pin pairs. Before each one it blinks the green LED
 * a number of times to say WHICH it is about to drive:
 *
 *     1 blink  -> DIR PB5  STEP PB0   (firmware axis 1)
 *     2 blinks -> DIR PB1  STEP PE4   (firmware axis 2)
 *     3 blinks -> DIR PE5  STEP PB4   (firmware axis 3)
 *     4 blinks -> DIR PA5  STEP PA6   (firmware axis 4)
 *
 * Then it moves that axis with DIR HIGH, pauses, and moves the same amount
 * back with DIR LOW. Net displacement is zero, so this is safe to run with
 * the cables already on the platform.
 *
 * WATCH THE FIRST of the two movements -- that is the DIR HIGH direction.
 * For each axis note (a) which corner's drum turned, and (b) whether that
 * first movement wound the string IN or paid it OUT.
 *
 * Firmware convention: a positive step delta should pay cable OUT. So any
 * axis whose DIR HIGH movement winds IN needs its DIR_SIGN flipped to -1.
 *
 * Travel is 400 steps out and 400 back: about 1/8 turn in 1/16 microstepping,
 * or 2 turns in full-step mode. No UART, no interrupts, 16 MHz PIOSC.
 *
 *   just flash calib
 */
#include "tm4c123.h"

typedef struct { uint32_t port; uint32_t bit; } pin_t;

/* Same assignments as src/steppers.c */
static const pin_t DIR_PIN[4]  = {
    { GPIOB, 1u << 5 }, { GPIOB, 1u << 1 }, { GPIOE, 1u << 5 }, { GPIOA, 1u << 5 },
};
static const pin_t STEP_PIN[4] = {
    { GPIOB, 1u << 0 }, { GPIOE, 1u << 4 }, { GPIOB, 1u << 4 }, { GPIOA, 1u << 6 },
};

#define AUX_HIGH (1u << 0)      /* PD0 */
#define AUX_LOW  (1u << 1)      /* PD1 */
#define LED_GRN  (1u << 3)      /* PF3 */
#define LED_RED  (1u << 1)      /* PF1 */

#define STEPS        400
#define PERIOD_US   5000u       /* 200 steps/s */
#define PULSE_US       5u

static void delay_us(uint32_t us)
{
    STCTRL = 0;
    STRELOAD = (g_cpu_hz / 1000000u) * us - 1u;
    STCURRENT = 0;
    STCTRL = 0x05;
    while ((STCTRL & 0x00010000u) == 0) { }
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

static void run(int axis, int high)
{
    GPIO_DATA(DIR_PIN[axis].port, DIR_PIN[axis].bit) = high ? DIR_PIN[axis].bit : 0;
    delay_us(5000);
    for (int i = 0; i < STEPS; i++) {
        GPIO_DATA(STEP_PIN[axis].port, STEP_PIN[axis].bit) = STEP_PIN[axis].bit;
        delay_us(PULSE_US);
        GPIO_DATA(STEP_PIN[axis].port, STEP_PIN[axis].bit) = 0;
        delay_us(PERIOD_US - PULSE_US);
    }
}

int main(void)
{
    for (int i = 0; i < 4; i++) {
        out(DIR_PIN[i].port, DIR_PIN[i].bit);
        out(STEP_PIN[i].port, STEP_PIN[i].bit);
    }
    out(GPIOD, AUX_HIGH | AUX_LOW);
    out(GPIOF, LED_GRN | LED_RED);
    GPIO_DATA(GPIOD, AUX_HIGH) = AUX_HIGH;
    GPIO_DATA(GPIOD, AUX_LOW)  = 0;

    for (;;) {
        for (int axis = 0; axis < 4; axis++) {
            for (int b = 0; b <= axis; b++) {          /* axis number in blinks */
                GPIO_DATA(GPIOF, LED_GRN) = LED_GRN; delay_ms(250);
                GPIO_DATA(GPIOF, LED_GRN) = 0;        delay_ms(250);
            }
            delay_ms(1500);
            GPIO_DATA(GPIOF, LED_GRN) = LED_GRN;      /* steady green: DIR HIGH leg */
            run(axis, 1);
            GPIO_DATA(GPIOF, LED_GRN) = 0;
            delay_ms(1500);
            GPIO_DATA(GPIOF, LED_RED) = LED_RED;      /* red: the return leg */
            run(axis, 0);
            GPIO_DATA(GPIOF, LED_RED) = 0;
            delay_ms(2500);
        }
        delay_ms(4000);                                /* longer gap before repeating */
    }
}
