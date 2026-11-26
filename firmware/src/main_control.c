/* CDPR controller. Everything that decides where the platform goes runs here:
   inverse kinematics, the trapezoid between two points, the soft limits and
   the stretch model. The host only ever sends intent.

   Protocol: one ASCII line in, one line out. 115200 8N1 on the ICDI VCP.

     PING              -> OK PONG
     STATUS            -> ST <state> <x> <y> <z> <l1..l4> <s1..s4>
     LIMITS            -> OK LIM <xy> <zmin> <zmax> <feedmax> <accelmax> <axismask>
     HOME <x> <y> <z>  declare the current pose; seeds cable lengths
     MOVE <x> <y> <z> [feed]
     JOG  <dx> <dy> <dz> [feed]
     ACCEL <mm/s2>
     TEST <axis 1-4> <steps> [steps/s]   raw stepping, no kinematics, no homing
     EN <0|1>          driver enable
     STOP / CLEAR      e-stop and release

   LED: red = e-stop, blue = not homed, green = ready, flashing green = moving. */
#include "tm4c123.h"
#include "steppers.h"
#include "planner.h"
#include "geom.h"
#include "uart.h"
#include <string.h>

#define LED_RED (1u<<1)
#define LED_BLU (1u<<2)
#define LED_GRN (1u<<3)
#define LED_ALL (LED_RED|LED_BLU|LED_GRN)
#define SW1     (1u<<4)            /* on-board button: hardware-independent e-stop */

static void led(uint32_t c) { GPIO_DATA(GPIOF, LED_ALL) = c; }

static void portf_init(void)
{
    gpio_enable_port(GPIOF);
    GPIO_AMSEL(GPIOF) &= ~(LED_ALL | SW1);
    GPIO_PCTL(GPIOF)  &= ~0x000FFFF0u;
    GPIO_AFSEL(GPIOF) &= ~(LED_ALL | SW1);
    GPIO_DIR(GPIOF)   |=  LED_ALL;
    GPIO_DIR(GPIOF)   &= ~SW1;
    GPIO_PUR(GPIOF)   |=  SW1;      /* SW1 is active low */
    GPIO_DEN(GPIOF)   |=  LED_ALL | SW1;
}

/* Hand-rolled: strtof pulls in newlib's reent/syscall layer, which on bare
   metal means stubbing out _sbrk, _read, _close and friends for no gain.
   Handles [-+]ddd.ddd, which is all the protocol ever sends. */
static float parse_f(const char **p)
{
    while (**p == ' ') (*p)++;
    float sign = 1.0f;
    if (**p == '-') { sign = -1.0f; (*p)++; }
    else if (**p == '+') (*p)++;
    float v = 0.0f;
    while (**p >= '0' && **p <= '9') v = v * 10.0f + (float)(*(*p)++ - '0');
    if (**p == '.') {
        (*p)++;
        float scale = 0.1f;
        while (**p >= '0' && **p <= '9') { v += (float)(*(*p)++ - '0') * scale; scale *= 0.1f; }
    }
    return sign * v;
}
static bool have_arg(const char *p) { while (*p == ' ') p++; return *p != 0; }

static const char *state_name(void)
{
    if (steppers_stopped())  return "ESTOP";
    if (!planner_homed())    return "NOHOME";
    if (planner_moving())    return "MOVING";
    return "IDLE";
}

static void send_status(void)
{
    vec3 p = planner_pose();
    float len[N_AXES];
    planner_lengths(len);
    uart_printf("ST %s %f %f %f", state_name(), (double)p.x, (double)p.y, (double)p.z);
    for (int i = 0; i < N_AXES; i++) uart_printf(" %f", (double)len[i]);
    for (int i = 0; i < N_AXES; i++) uart_printf(" %d", (int)steppers_position_steps(i));
    uart_puts("\n");
}

static void handle(char *line)
{
    const char *a = line;
    while (*a && *a != ' ') a++;            /* a -> arguments */
    size_t cmdlen = (size_t)(a - line);

    #define IS(s) (cmdlen == strlen(s) && !strncmp(line, s, cmdlen))

    if (IS("PING")) { uart_puts("OK PONG\n"); return; }
    if (IS("STATUS")) { send_status(); return; }
    if (IS("LIMITS")) {
        uart_printf("OK LIM %f %f %f %f %f %d\n", (double)LIM_XY, (double)LIM_Z_MIN,
                    (double)LIM_Z_MAX, (double)FEED_MAX, (double)ACCEL_MAX, (int)AXIS_MASK);
        return;
    }
    if (IS("STOP"))  { steppers_estop(); planner_abort(); uart_puts("OK STOP\n"); return; }
    if (IS("CLEAR")) { steppers_clear_estop(); uart_puts("OK CLEAR\n"); return; }
    if (IS("EN")) {
#if EN_HARDWIRED
        /* Say so rather than silently doing nothing: someone who thinks they
           disabled the drivers might put their hands in. */
        uart_puts("ERR enable is strapped to PD1, drivers are always on\n");
#else
        float v = parse_f(&a);
        steppers_enable(v > 0.5f);
        uart_printf("OK EN %d\n", v > 0.5f);
#endif
        return;
    }
    if (IS("ACCEL")) {
        planner_set_accel(parse_f(&a));
        uart_printf("OK ACCEL %f\n", (double)planner_accel());
        return;
    }
    if (IS("TEST")) {
        if (steppers_stopped()) { uart_puts("ERR estop active\n"); return; }
        int axis = (int)parse_f(&a);
        int steps = (int)parse_f(&a);
        float sps = have_arg(a) ? parse_f(&a) : 800.0f;
        if (axis < 1 || axis > N_AXES || steps == 0) { uart_puts("ERR TEST <1-4> <steps> [sps]\n"); return; }
        if (!AXIS_ON(axis - 1)) { uart_printf("ERR axis %d disabled (AXIS_MASK)\n", axis); return; }
        /* Hand the axes back to raw stepping: otherwise the planner would
           overwrite the target on its very next tick. Re-home afterwards. */
        planner_unhome();
        steppers_test(axis - 1, steps, sps);
        uart_printf("OK TEST axis %d %d steps at %f /s, %f s\n", axis, steps,
                    (double)sps, (double)((steps < 0 ? -steps : steps) / sps));
        return;
    }
    if (IS("HOME")) {
        vec3 p = { 0.0f, 0.0f, 150.0f };
        if (have_arg(a)) { p.x = parse_f(&a); p.y = parse_f(&a); p.z = parse_f(&a); }
        if (!ik_in_bounds(p.x, p.y, p.z)) { uart_puts("ERR out of bounds\n"); return; }
        planner_home(p);
        if (!planner_homed()) { uart_puts("ERR unreachable\n"); return; }
        uart_printf("OK HOME %f %f %f\n", (double)p.x, (double)p.y, (double)p.z);
        return;
    }
    if (IS("MOVE") || IS("JOG")) {
        if (steppers_stopped())  { uart_puts("ERR estop active\n"); return; }
        if (!planner_homed())    { uart_puts("ERR not homed\n"); return; }
        vec3 cur = planner_pose(), t;
        float dx = parse_f(&a), dy = parse_f(&a), dz = parse_f(&a);
        float feed = have_arg(a) ? parse_f(&a) : FEED_DEFAULT;
        if (IS("JOG")) { t.x = cur.x + dx; t.y = cur.y + dy; t.z = cur.z + dz; }
        else           { t.x = dx; t.y = dy; t.z = dz; }
        if (!ik_in_bounds(t.x, t.y, t.z)) { uart_puts("ERR out of bounds\n"); return; }
        if (!planner_move_to(t, feed))    { uart_puts("ERR rejected\n"); return; }
        uart_printf("OK MOVE %f %f %f\n", (double)t.x, (double)t.y, (double)t.z);
        return;
    }
    uart_puts("ERR unknown\n");
    #undef IS
}

int main(void)
{
    char line[96];
    uint32_t last_tx = 0, blink = 0;
    bool sw_prev = true;

    bool pll = clock_init_80mhz();
    portf_init();
    uart_init(115200);
    steppers_init();
    steppers_enable(true);
    uart_printf("OK CDPR ready, axes 0x%d, clock %u Hz%s\n", (int)AXIS_MASK,
                (unsigned)g_cpu_hz, pll ? "" : "  (PLL DID NOT LOCK: check the 16 MHz crystal)");

    for (;;) {
        if (uart_line(line, sizeof line)) handle(line);

        /* on-board button: an e-stop that does not depend on the host */
        bool sw = (GPIO_DATA(GPIOF, SW1) & SW1) != 0;
        if (sw_prev && !sw) { steppers_estop(); planner_abort(); uart_puts("ST ESTOP button\n"); }
        sw_prev = sw;

        if (steppers_ctrl_due()) planner_tick();

        uint32_t now = steppers_millis();
        if (now - last_tx >= 100u) {            /* 10 Hz telemetry */
            last_tx = now;
            send_status();
            blink++;
        }
        if (steppers_stopped())      led(LED_RED);
        else if (!planner_homed())   led(LED_BLU);
        else if (planner_moving())   led((blink & 1) ? LED_GRN : 0);
        else                         led(LED_GRN);
    }
}
