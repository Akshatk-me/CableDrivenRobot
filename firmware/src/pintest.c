/* Static level test: hold PB0 (STEP) and PB5 (DIR) high for 5 s, low for 5 s,
 * forever. The green LED mirrors the state.
 *
 * This is a DMM test, not a motion test. Put the black probe on the driver's
 * GND pin and the red probe on its STEP pin: it must swing 0 V <-> 3.3 V in
 * step with the LED. Then do the same on DIR. If a pin stays flat while the
 * LED changes, that wire is the fault -- wrong terminal, or not making
 * contact in the screw clamp.
 *
 * Holding STEP high is harmless: the DRV8825 advances on the rising edge only.
 *
 *   just flash pintest
 */
#include "tm4c123.h"

#define STEP_PIN (1u << 0)   /* PB0 */
#define DIR_PIN  (1u << 5)   /* PB5 */
#define AUX_HIGH (1u << 0)   /* PD0 */
#define AUX_LOW  (1u << 1)   /* PD1 */
#define LED_GRN  (1u << 3)   /* PF3 */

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
    GPIO_DATA(GPIOD, AUX_HIGH) = AUX_HIGH;
    GPIO_DATA(GPIOD, AUX_LOW)  = 0;

    for (;;) {
        GPIO_DATA(GPIOB, STEP_PIN | DIR_PIN) = STEP_PIN | DIR_PIN;
        GPIO_DATA(GPIOF, LED_GRN) = LED_GRN;
        delay_ms(5000);
        GPIO_DATA(GPIOB, STEP_PIN | DIR_PIN) = 0;
        GPIO_DATA(GPIOF, LED_GRN) = 0;
        delay_ms(5000);
    }
}
