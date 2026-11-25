/* Stage 2: all four cables move, with the placeholder stretch/creep model
   applied on top of the commanded geometry.
   Red   = drivers disabled / idle
   Green = moving
   Blue  = holding, applying creep compensation only                        */
#include "tm4c123.h"
#include "steppers.h"
#include "cable.h"
#include <math.h>

#define LED_RED (1u<<1)
#define LED_BLU (1u<<2)
#define LED_GRN (1u<<3)
#define LED_ALL (LED_RED|LED_BLU|LED_GRN)

#define START_LEN_MM  600.0f     /* whatever homing leaves on each cable */
#define STROKE_MM      20.0f
#define SPEED_MM_S     30.0f
#define HOLD_MS        10000u

static float g_geom[N_AXES];     /* what we are asking the geometry for */

static void led(uint32_t c) { GPIO_DATA(GPIOF, LED_ALL) = c; }

/* Drive each drum to the compensated length for right now. Called both during
   moves and while holding: creep keeps accumulating when nothing is moving,
   which is exactly the error a position-only controller never sees.

   Worked in STEPS, not mm. Commanding a mm delta and remembering what we asked
   for would drift by up to half a step every call, and the hold loop calls this
   hundreds of times; comparing against the actual step count cannot drift. */
static void follow(uint32_t t_ms, float speed)
{
    float delta[N_AXES];
    bool any = false;
    for (int i = 0; i < N_AXES; i++) {
        float from_home = cable_spool_len_mm(i, t_ms) - START_LEN_MM;
        int32_t want = (int32_t)lroundf(from_home * STEPS_PER_MM);
        int32_t d = want - steppers_position_steps(i);
        delta[i] = (float)d / STEPS_PER_MM;
        if (d) any = true;
    }
    if (!any) return;
    steppers_move(delta, speed);
    steppers_wait();
}

int main(void)
{
    clock_init_80mhz();

    gpio_enable_port(GPIOF);
    GPIO_AMSEL(GPIOF) &= ~LED_ALL;  GPIO_PCTL(GPIOF) &= ~0x0000FFF0u;
    GPIO_AFSEL(GPIOF) &= ~LED_ALL;  GPIO_DIR(GPIOF)  |= LED_ALL;
    GPIO_DEN(GPIOF)   |=  LED_ALL;
    led(LED_RED);

    for (int i = 0; i < N_AXES; i++) g_geom[i] = START_LEN_MM;
    cable_init(g_geom);
    steppers_init();
    steppers_enable(true);

    for (;;) {
        for (int phase = 0; phase < 2; phase++) {
            led(LED_GRN);
            for (int i = 0; i < N_AXES; i++) {
                g_geom[i] += (phase == 0 ? -STROKE_MM : +STROKE_MM);
                cable_set_target(i, g_geom[i]);
            }
            follow(steppers_millis(), SPEED_MM_S);

            led(LED_BLU);                       /* hold: creep compensation only */
            uint32_t t0 = steppers_millis();
            while (steppers_millis() - t0 < HOLD_MS)
                follow(steppers_millis(), 1.0f);
        }
    }
}
