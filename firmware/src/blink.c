/* Stage 1: prove the toolchain, the flasher and the board.
   Runs on the 16 MHz internal oscillator -- no PLL, so there is nothing that
   can hang before the first blink. The RGB LED is on PF1 (red), PF2 (blue),
   PF3 (green), wired to the MCU on the LaunchPad itself. */
#include "tm4c123.h"

#define LED_RED   (1u << 1)
#define LED_BLUE  (1u << 2)
#define LED_GREEN (1u << 3)
#define LED_ALL   (LED_RED | LED_BLUE | LED_GREEN)

int main(void)
{
    gpio_enable_port(GPIOF);
    GPIO_AMSEL(GPIOF) &= ~LED_ALL;
    GPIO_PCTL(GPIOF)  &= ~0x0000FFF0u;
    GPIO_AFSEL(GPIOF) &= ~LED_ALL;
    GPIO_DIR(GPIOF)   |=  LED_ALL;
    GPIO_DEN(GPIOF)   |=  LED_ALL;

    for (;;) {
        GPIO_DATA(GPIOF, LED_ALL) = LED_GREEN;
        delay_ms(250);
        GPIO_DATA(GPIOF, LED_ALL) = 0;
        delay_ms(250);
    }
}
