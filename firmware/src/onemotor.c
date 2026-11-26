/* One stepper, back and forth, forever. No UART, no host, no serial link.
 *
 * Useful when the LaunchPad's virtual COM port is unavailable: this needs
 * nothing but the debug probe to flash it.
 *
 * Pick the axis here. Pin pairs match src/steppers.c:
 *     1: DIR PB5 STEP PB0     3: DIR PE5 STEP PB4
 *     2: DIR PB1 STEP PE4     4: DIR PA5 STEP PA6
 */
#define ONEMOTOR_AXIS 4

/* Half a turn out, pause, half a turn back, pause. Net travel is zero, so it
 * is safe to leave running with cables attached. The green LED is on during
 * the DIR HIGH leg and the red LED during the return, so you can tell which
 * direction you are watching from across the room.
 */
#include "tm4c123.h"

typedef struct { uint32_t port; uint32_t bit; } pin_t;

static const pin_t DIR_PIN[4] = {
    { GPIOB, 1u << 5 }, { GPIOB, 1u << 1 }, { GPIOE, 1u << 5 }, { GPIOA, 1u << 5 },
};
static const pin_t STEP_PIN[4] = {
    { GPIOB, 1u << 0 }, { GPIOE, 1u << 4 }, { GPIOB, 1u << 4 }, { GPIOA, 1u << 6 },
};

#define AX        (ONEMOTOR_AXIS - 1)
#define AUX_HIGH  (1u << 0)      /* PD0 */
#define AUX_LOW   (1u << 1)      /* PD1 */
#define LED_RED   (1u << 1)
#define LED_GRN   (1u << 3)

#define STEPS         200        /* 1/16 turn microstepped, 1 turn in full-step */
#define PERIOD_US   5000u        /* 200 steps/s */
#define PULSE_US       5u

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
    out(DIR_PIN[AX].port, DIR_PIN[AX].bit);
    out(STEP_PIN[AX].port, STEP_PIN[AX].bit);
    out(GPIOD, AUX_HIGH | AUX_LOW);
    out(GPIOF, LED_RED | LED_GRN);
    GPIO_DATA(GPIOD, AUX_HIGH) = AUX_HIGH;
    GPIO_DATA(GPIOD, AUX_LOW)  = 0;

    for (;;) {
        for (int leg = 0; leg < 2; leg++) {
            int high = (leg == 0);
            GPIO_DATA(DIR_PIN[AX].port, DIR_PIN[AX].bit) = high ? DIR_PIN[AX].bit : 0;
            GPIO_DATA(GPIOF, LED_RED | LED_GRN) = high ? LED_GRN : LED_RED;
            delay_us(5000);
            for (int i = 0; i < STEPS; i++) {
                GPIO_DATA(STEP_PIN[AX].port, STEP_PIN[AX].bit) = STEP_PIN[AX].bit;
                delay_us(PULSE_US);
                GPIO_DATA(STEP_PIN[AX].port, STEP_PIN[AX].bit) = 0;
                delay_us(PERIOD_US - PULSE_US);
            }
            GPIO_DATA(GPIOF, LED_RED | LED_GRN) = 0;
            delay_ms(1000);
        }
    }
}
