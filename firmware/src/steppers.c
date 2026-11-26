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

static volatile int32_t  g_pos[N_AXES];      /* absolute steps; 0 = the homed pose */
static volatile int32_t  g_target[N_AXES];
static volatile uint32_t g_rate[N_AXES];     /* steps per tick, Q16 */
static volatile uint32_t g_acc[N_AXES];
static volatile uint32_t g_ticks;
static volatile bool     g_estop;
static volatile bool     g_ctrl_due;

static void set_dir_pin(int i, int8_t dir)
{
    bool level = (dir * DIR_SIGN[i]) > 0;
    GPIO_DATA(DIR_PORT, DIR_BIT[i]) = level ? DIR_BIT[i] : 0;
}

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
    if (on) delay_ms(2);                            /* let the charge pumps come up */
}

void steppers_estop(void)
{
    disable_irq();
    g_estop = true;
    for (int i = 0; i < N_AXES; i++) { g_target[i] = g_pos[i]; g_rate[i] = 0; g_acc[i] = 0; }
    enable_irq();
    GPIO_DATA(STEP_PORT, STEP_MASK) = 0;
    /* drivers stay enabled on purpose: see the header */
}

void steppers_clear_estop(void) { g_estop = false; }
bool steppers_stopped(void) { return g_estop; }

void steppers_seed(const int32_t steps[N_AXES])
{
    disable_irq();
    for (int i = 0; i < N_AXES; i++) {
        g_pos[i] = steps[i]; g_target[i] = steps[i]; g_rate[i] = 0; g_acc[i] = 0;
    }
    enable_irq();
}

bool steppers_busy(void)
{
    for (int i = 0; i < N_AXES; i++) if (g_pos[i] != g_target[i]) return true;
    return false;
}

void steppers_wait(void) { while (steppers_busy()) { __asm volatile ("wfi"); } }
int32_t steppers_position_steps(int axis) { return g_pos[axis]; }
uint32_t steppers_millis(void) { return g_ticks / (ISR_HZ / 1000u); }

bool steppers_ctrl_due(void)
{
    if (!g_ctrl_due) return false;
    g_ctrl_due = false;
    return true;
}

void steppers_stream(const int32_t target_steps[N_AXES], uint32_t ticks)
{
    if (g_estop || ticks == 0) return;
    disable_irq();
    for (int i = 0; i < N_AXES; i++) {
        int32_t d = target_steps[i] - g_pos[i];
        g_target[i] = target_steps[i];
        uint32_t mag = (uint32_t)(d < 0 ? -d : d);
        /* one step per tick is the ceiling; anything more is a commanded speed
           the hardware cannot produce, so clamp rather than silently alias */
        uint32_t rate = (mag << 16) / ticks;
        g_rate[i] = rate > 65536u ? 65536u : rate;
        if (d) set_dir_pin(i, d > 0 ? +1 : -1);
    }
    enable_irq();
}

void steppers_move(const float delta_mm[N_AXES], float speed_mm_s)
{
    int32_t tgt[N_AXES];
    float longest = 0.0f;
    for (int i = 0; i < N_AXES; i++) {
        float s = delta_mm[i] * STEPS_PER_MM;
        tgt[i] = g_pos[i] + (int32_t)(s < 0 ? s - 0.5f : s + 0.5f);
        float a = s < 0 ? -s : s;
        if (a > longest) longest = a;
    }
    if (longest < 0.5f) return;
    float sps = speed_mm_s * STEPS_PER_MM;
    if (sps > (float)ISR_HZ) sps = (float)ISR_HZ;
    uint32_t ticks = (uint32_t)(longest / sps * (float)ISR_HZ);
    steppers_stream(tgt, ticks ? ticks : 1u);
    delay_ms(1);   /* DIR must be stable ~650 ns before a STEP edge */
}

void SysTick_Handler(void)
{
    uint32_t fire = 0;
    g_ticks++;
    if (g_ticks % TICKS_PER_CTRL == 0) g_ctrl_due = true;
    if (g_estop) return;

    for (int i = 0; i < N_AXES; i++) {
        int32_t d = g_target[i] - g_pos[i];
        if (!d) continue;
        g_acc[i] += g_rate[i];
        if (g_acc[i] >= 65536u) {
            g_acc[i] -= 65536u;
            fire |= STEP_BIT[i];
            g_pos[i] += (d > 0) ? +1 : -1;
        }
    }
    if (!fire) return;

    GPIO_DATA(STEP_PORT, STEP_MASK) = fire;
    /* DRV8825 needs >= 1.9 us high. ~3 us at 80 MHz, well inside the 50 us tick. */
    for (volatile int d = 0; d < 40; d++) { __asm volatile ("nop"); }
    GPIO_DATA(STEP_PORT, STEP_MASK) = 0;
}
