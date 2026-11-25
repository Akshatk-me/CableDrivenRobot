#include "tm4c123.h"
#include "steppers.h"

/* ---- wiring (see firmware/README.md for the terminal-block map) -------------
   STEP  axis 0..3 : PB0 PB1 PB4 PB5     all on one terminal block
   DIR   axis 0..3 : PD0 PD1 PD2 PD3     all on one terminal block
   ~ENABLE (shared): PE1
   PD0/PD1 are bridged to PB6/PB7 by R9/R10 on the LaunchPad, so do not also
   use PB6 or PB7 unless you lift those resistors. ------------------------- */
#define STEP_PORT GPIOB
#define DIR_PORT  GPIOD
#define EN_PORT   GPIOE
#define EN_PIN    (1u << 1)

static const uint8_t STEP_BIT[N_AXES] = { 1u << 0, 1u << 1, 1u << 4, 1u << 5 };
static const uint8_t DIR_BIT[N_AXES]  = { 1u << 0, 1u << 1, 1u << 2, 1u << 3 };
static const uint8_t STEP_MASK = (1u << 0) | (1u << 1) | (1u << 4) | (1u << 5);
static const uint8_t DIR_MASK  = 0x0Fu;

/* A cable that pays OUT is + ; flip an entry if a motor turns the wrong way. */
static const int8_t DIR_SIGN[N_AXES] = { +1, +1, +1, +1 };

static volatile int32_t  g_pos[N_AXES];        /* steps, signed, 0 = where homing left it */
static volatile int32_t  g_remaining[N_AXES];  /* steps still to do, always >= 0 */
static volatile int8_t   g_dir[N_AXES];
static volatile uint32_t g_rate[N_AXES];       /* steps per tick, Q16 */
static volatile uint32_t g_acc[N_AXES];
static volatile uint32_t g_ticks;

void steppers_init(void)
{
    gpio_enable_port(STEP_PORT);
    gpio_enable_port(DIR_PORT);
    gpio_enable_port(EN_PORT);

    GPIO_AMSEL(STEP_PORT) &= ~STEP_MASK;  GPIO_AFSEL(STEP_PORT) &= ~STEP_MASK;
    GPIO_DIR(STEP_PORT)   |=  STEP_MASK;  GPIO_DEN(STEP_PORT)   |=  STEP_MASK;
    GPIO_AMSEL(DIR_PORT)  &= ~DIR_MASK;   GPIO_AFSEL(DIR_PORT)  &= ~DIR_MASK;
    GPIO_DIR(DIR_PORT)    |=  DIR_MASK;   GPIO_DEN(DIR_PORT)    |=  DIR_MASK;
    GPIO_AMSEL(EN_PORT)   &= ~EN_PIN;     GPIO_AFSEL(EN_PORT)   &= ~EN_PIN;
    GPIO_DIR(EN_PORT)     |=  EN_PIN;     GPIO_DEN(EN_PORT)     |=  EN_PIN;

    GPIO_DATA(STEP_PORT, STEP_MASK) = 0;
    steppers_enable(false);

    STRELOAD = (F_CPU_HZ / ISR_HZ) - 1u;
    STCURRENT = 0;
    SHPR3 = (SHPR3 & 0x00FFFFFF) | (1u << 29);   /* SysTick priority 1 */
    STCTRL = 0x07;                                /* core clock, interrupt, enable */
    enable_irq();
}

void steppers_enable(bool on)
{
    GPIO_DATA(EN_PORT, EN_PIN) = on ? 0 : EN_PIN;   /* ~ENABLE: low = driver on */
    if (on) delay_ms(2);                            /* let the DRV8825 charge pumps come up */
}

bool steppers_busy(void)
{
    for (int i = 0; i < N_AXES; i++) if (g_remaining[i]) return true;
    return false;
}

void steppers_wait(void) { while (steppers_busy()) { __asm volatile ("wfi"); } }

int32_t steppers_position_steps(int axis) { return g_pos[axis]; }

void steppers_move(const float delta_mm[N_AXES], float speed_mm_s)
{
    int32_t steps[N_AXES];
    int32_t longest = 0;

    for (int i = 0; i < N_AXES; i++) {
        float s = delta_mm[i] * STEPS_PER_MM;
        steps[i] = (int32_t)(s < 0 ? s - 0.5f : s + 0.5f);
        int32_t a = steps[i] < 0 ? -steps[i] : steps[i];
        if (a > longest) longest = a;
    }
    if (longest == 0) return;

    /* The longest axis runs at the commanded speed; the others are scaled down
       so all four finish on the same tick. One step per tick is the ceiling. */
    float fastest = speed_mm_s * STEPS_PER_MM;          /* steps per second */
    if (fastest > (float)ISR_HZ) fastest = (float)ISR_HZ;
    float rate_fast = fastest / (float)ISR_HZ;          /* steps per tick */

    disable_irq();
    for (int i = 0; i < N_AXES; i++) {
        int32_t a = steps[i] < 0 ? -steps[i] : steps[i];
        g_dir[i] = (steps[i] >= 0) ? +1 : -1;
        g_remaining[i] = a;
        g_acc[i] = 0;
        g_rate[i] = (uint32_t)(rate_fast * ((float)a / (float)longest) * 65536.0f);
        int8_t level = (g_dir[i] * DIR_SIGN[i]) > 0;
        GPIO_DATA(DIR_PORT, DIR_BIT[i]) = level ? DIR_BIT[i] : 0;
    }
    enable_irq();
    delay_ms(1);     /* DRV8825 wants DIR stable ~650 ns before a STEP edge */
}

uint32_t steppers_millis(void) { return g_ticks / (ISR_HZ / 1000u); }

void SysTick_Handler(void)
{
    uint32_t fire = 0;
    g_ticks++;

    for (int i = 0; i < N_AXES; i++) {
        if (!g_remaining[i]) continue;
        g_acc[i] += g_rate[i];
        if (g_acc[i] >= 65536u) {
            g_acc[i] -= 65536u;
            fire |= STEP_BIT[i];
            g_pos[i] += g_dir[i];
            g_remaining[i]--;
        }
    }
    if (!fire) return;

    GPIO_DATA(STEP_PORT, STEP_MASK) = fire;
    /* DRV8825 needs >= 1.9 us high. ~3 us at 80 MHz, well inside the 50 us tick. */
    for (volatile int d = 0; d < 40; d++) { __asm volatile ("nop"); }
    GPIO_DATA(STEP_PORT, STEP_MASK) = 0;
}
