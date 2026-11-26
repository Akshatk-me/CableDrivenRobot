#include "tm4c123.h"
#include "steppers.h"

/* ---- wiring -----------------------------------------------------------
   STEP and DIR are paired per axis so each driver takes one two-wire run from
   adjacent terminals. All eight sit on the top-right block, 3.3 V at its end.

     axis 1   DIR PB5   STEP PB0
     axis 2   DIR PB1   STEP PE4
     axis 3   DIR PE5   STEP PB4
     axis 4   DIR PA5   STEP PA6
     ~ENABLE  strapped to PD1 (0 V) at the drivers, so PE1 is unused and left
              as an input. See EN_HARDWIRED in steppers.h.
     3V3 OUT  PD0, driven permanently high as the logic-high source for every
              driver's RST+SLP jumper and M2 (1/16 microstepping)
     0V REF   PD1, driven permanently low -- a logic reference only, never a
              power ground (see the note by AUXGND_PORT)

   Note the pairs are adjacent but neighbouring terminals across a pair
   boundary belong to different axes (… PE4 | PB1 PB0 | PB5 …), so label the
   looms. This pinout touches no breakout connector: J5/J6 (PD0, PF0-PF4),
   J7 (PC5/PC6) and J8 (PD6/PD7) are all left free, as are PA0/PA1 for the
   debug UART, PC0-PC3 for JTAG, and PB6/PB7 (bridged to PD0/PD1 by R9/R10).
   ---------------------------------------------------------------------- */
#define EN_PORT   GPIOE
#define EN_PIN    (1u << 1)

/* PD0 held high as the logic-high rail for every driver's RST+SLP jumper and
   M2 (1/16 microstepping).
   CAVEATS: PD0 is bridged to PB6 by R9 on the LaunchPad, so PB6 is the same
   net and also sits at 3.3 V -- wire nothing to PB6. PD0 is also pin IN_B of
   breakout connector J5, which now carries a permanent logic high; leave J5
   unused. If the real 3.3 V rail is ALSO strapped to this terminal that is
   harmless: both ends are at the same potential, so no current flows. */
#define AUX3V3_PORT GPIOD
#define AUX3V3_PIN  (1u << 0)

/* PD1 held low as a logic-level 0 V reference next to the 3.3 V on PD0: a
   DMM black-probe point, or somewhere to strap a driver's M0/M1 low.
   NOT A POWER GROUND. A GPIO sinks a few mA; the DRV8825's GND pin carries
   the motor return current and must go to the real GND terminal. PD1 is
   bridged to PB7 by R10, so PB7 is this same net -- leave it unwired. */
#define AUXGND_PORT GPIOD
#define AUXGND_PIN  (1u << 1)

typedef struct { uint32_t port; uint8_t bit; } pin_t;

static const pin_t STEP_PIN[N_AXES] = {
    { GPIOB, 1u << 0 }, { GPIOE, 1u << 4 }, { GPIOB, 1u << 4 }, { GPIOA, 1u << 6 },
};
static const pin_t DIR_PIN[N_AXES] = {
    { GPIOB, 1u << 5 }, { GPIOB, 1u << 1 }, { GPIOE, 1u << 5 }, { GPIOA, 1u << 5 },
};

/* A cable that pays OUT is + ; flip an entry if a motor turns the wrong way.
   Measured on the bench with src/onemotor.c (DIR HIGH leg = the + direction):
     axis 1  right-bottom drum   DIR HIGH pays out   -> +1
     axis 2  left-top drum       vibrates, no rotation (coil pairing) -- unknown
     axis 3  not yet observed
     axis 4  DIR HIGH pulls in   -> -1                                        */
static const int8_t DIR_SIGN[N_AXES] = { +1, +1, +1, -1 };

/* STEP pins now span three ports, so the ISR pulses one masked write per port
   rather than one for the lot. Built once at init. */
static uint32_t s_port[N_AXES];       /* distinct ports carrying a STEP pin */
static uint8_t  s_portmask[N_AXES];   /* all STEP bits on that port */
static uint8_t  s_axis_port[N_AXES];  /* index into the two above, per axis */
static int      s_nports;

static void pin_out(pin_t p)
{
    gpio_enable_port(p.port);
    GPIO_AMSEL(p.port) &= ~(uint32_t)p.bit;
    GPIO_AFSEL(p.port) &= ~(uint32_t)p.bit;
    GPIO_DIR(p.port)   |=  (uint32_t)p.bit;
    GPIO_DEN(p.port)   |=  (uint32_t)p.bit;
}

static volatile int32_t  g_pos[N_AXES];      /* absolute steps; 0 = the homed pose */
static volatile int32_t  g_target[N_AXES];
static volatile uint32_t g_rate[N_AXES];     /* steps per tick, Q16 */
static volatile uint32_t g_acc[N_AXES];
static volatile uint32_t g_ticks;
static volatile bool     g_estop;
static volatile bool     g_ctrl_due;
/* STEP must stay high >= 1.9 us (DRV8825). A fixed loop count would be five
   times longer in real time at 16 MHz than at 80, so derive it from the clock. */
static volatile uint32_t g_pulse_loops = 40;

static void set_dir_pin(int i, int8_t dir)
{
    bool level = (dir * DIR_SIGN[i]) > 0;
    GPIO_DATA(DIR_PIN[i].port, DIR_PIN[i].bit) = level ? DIR_PIN[i].bit : 0;
}

void steppers_init(void)
{
    s_nports = 0;
    for (int i = 0; i < N_AXES; i++) {
        s_axis_port[i] = 0;
        if (!AXIS_ON(i)) continue;      /* leave its pins as inputs entirely */
        pin_out(STEP_PIN[i]);
        pin_out(DIR_PIN[i]);
        int k = 0;
        while (k < s_nports && s_port[k] != STEP_PIN[i].port) k++;
        if (k == s_nports) { s_port[k] = STEP_PIN[i].port; s_portmask[k] = 0; s_nports++; }
        s_portmask[k] |= STEP_PIN[i].bit;
        s_axis_port[i] = (uint8_t)k;
    }
    for (int k = 0; k < s_nports; k++) GPIO_DATA(s_port[k], s_portmask[k]) = 0;

#if !EN_HARDWIRED
    gpio_enable_port(EN_PORT);
    GPIO_AMSEL(EN_PORT) &= ~EN_PIN;  GPIO_AFSEL(EN_PORT) &= ~EN_PIN;
    GPIO_DIR(EN_PORT)   |=  EN_PIN;  GPIO_DEN(EN_PORT)   |=  EN_PIN;
    steppers_enable(false);
#endif

    /* PD0 as a 3.3 V source for the drivers' RST/SLP and M2 straps. Load is
       12 CMOS inputs with ~100k internal pull-downs, about 0.4 mA all told;
       8 mA drive gives a wide margin. It comes up high before anything else
       is touched so the drivers are never left asleep mid-configuration. */
    pin_out((pin_t){ AUX3V3_PORT, AUX3V3_PIN });
    GPIO_DR8R(AUX3V3_PORT) |= AUX3V3_PIN;
    GPIO_DATA(AUX3V3_PORT, AUX3V3_PIN) = AUX3V3_PIN;

    pin_out((pin_t){ AUXGND_PORT, AUXGND_PIN });
    GPIO_DR8R(AUXGND_PORT) |= AUXGND_PIN;
    GPIO_DATA(AUXGND_PORT, AUXGND_PIN) = 0;

    g_pulse_loops = (g_cpu_hz / 1000000u) * 3u / 4u;   /* ~3 us, 4 cycles a turn */
    STRELOAD = (g_cpu_hz / ISR_HZ) - 1u;
    STCURRENT = 0;
    SHPR3 = (SHPR3 & 0x00FFFFFF) | (1u << 29);   /* SysTick priority 1 */
    STCTRL = 0x07;                                /* core clock, interrupt, enable */
    enable_irq();
}

void steppers_enable(bool on)
{
#if EN_HARDWIRED
    (void)on;          /* ENBL is strapped to PD1; nothing to drive */
#else
    GPIO_DATA(EN_PORT, EN_PIN) = on ? 0 : EN_PIN;   /* ~ENABLE: low = driver on */
    if (on) delay_ms(2);                            /* let the charge pumps come up */
#endif
}

void steppers_estop(void)
{
    disable_irq();
    g_estop = true;
    for (int i = 0; i < N_AXES; i++) { g_target[i] = g_pos[i]; g_rate[i] = 0; g_acc[i] = 0; }
    enable_irq();
    for (int k = 0; k < s_nports; k++) GPIO_DATA(s_port[k], s_portmask[k]) = 0;
    /* drivers stay enabled on purpose: see the header */
}

void steppers_clear_estop(void) { g_estop = false; }
bool steppers_stopped(void) { return g_estop; }

void steppers_test(int axis, int32_t delta, float sps)
{
    int32_t tgt[N_AXES];
    if (axis < 0 || axis >= N_AXES || delta == 0 || !AXIS_ON(axis)) return;
    for (int i = 0; i < N_AXES; i++) tgt[i] = g_pos[i];
    tgt[axis] = g_pos[axis] + delta;
    if (sps < 1.0f) sps = 800.0f;
    if (sps > (float)ISR_HZ) sps = (float)ISR_HZ;
    uint32_t mag = (uint32_t)(delta < 0 ? -delta : delta);
    uint32_t ticks = (uint32_t)((float)mag / sps * (float)ISR_HZ);
    steppers_stream(tgt, ticks ? ticks : 1u);
    delay_ms(1);
}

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
        if (!AXIS_ON(i)) { g_target[i] = g_pos[i]; g_rate[i] = 0; continue; }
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
    uint8_t fire[N_AXES] = { 0 };
    bool any = false;
    g_ticks++;
    if (g_ticks % TICKS_PER_CTRL == 0) g_ctrl_due = true;
    if (g_estop) return;

    for (int i = 0; i < N_AXES; i++) {
        int32_t d = g_target[i] - g_pos[i];
        if (!d || !AXIS_ON(i)) continue;
        g_acc[i] += g_rate[i];
        if (g_acc[i] >= 65536u) {
            g_acc[i] -= 65536u;
            fire[s_axis_port[i]] |= STEP_PIN[i].bit;
            g_pos[i] += (d > 0) ? +1 : -1;
            any = true;
        }
    }
    if (!any) return;

    for (int k = 0; k < s_nports; k++) GPIO_DATA(s_port[k], s_portmask[k]) = fire[k];
    for (volatile uint32_t d = 0; d < g_pulse_loops; d++) { __asm volatile ("nop"); }
    for (int k = 0; k < s_nports; k++) GPIO_DATA(s_port[k], s_portmask[k]) = 0;
}
