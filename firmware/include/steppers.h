#ifndef STEPPERS_H
#define STEPPERS_H
#include <stdint.h>
#include <stdbool.h>

/* ENBL on every driver is strapped to PD1 (held at 0 V), so the drivers are
   always on and PE1 is unused. Set to 0 and wire ENBL to PE1 to get software
   enable back. On a suspended robot "always on" is the safer default: the one
   thing you never want is the motors freeing and the platform dropping. */
#define EN_HARDWIRED 1

#define N_AXES 4

/* Which axes are physically wired and working: one bit per axis, LSB = axis 1.
   A disabled axis never has its STEP or DIR pin configured -- the pins stay as
   high-impedance inputs, so nothing is driven into a half-built driver. The
   step generator skips it and TEST refuses it.
       0x1 = axis 1 only      0xF = all four
   0x9 = axes 1 and 4. Axis 2 vibrates without turning (coil pairing) and
   axis 3 is not yet verified, so both stay off. */
#define AXIS_MASK 0x9u
#define AXIS_ON(i) ((AXIS_MASK >> (i)) & 1u)
#define ISR_HZ 20000u                 /* step-generator tick; also the max step rate */
#define CTRL_HZ 200u                  /* planner rate; ISR_HZ must divide by it exactly */
#define TICKS_PER_CTRL (ISR_HZ / CTRL_HZ)

/* Geometry, from sim/params.yaml and hardware/CAD/cdpr_frame_v2.
   drum_R_eff = 9.85 mm is the CABLE CENTRELINE radius on the winch drum, not
   the drum OD: see cdpr_swivel_pulley.py. Re-measure it on the built drum. */
#define DRUM_R_EFF_MM   9.85f
#define FULL_STEPS_REV  200
#define MICROSTEPS      16            /* DRV8825 MODE2 high, MODE1/MODE0 low */
#define STEPS_PER_MM    ((FULL_STEPS_REV * MICROSTEPS) / (2.0f * 3.14159265f * DRUM_R_EFF_MM))

void steppers_init(void);
void steppers_enable(bool on);        /* ~ENABLE is active low and shared by all four */

/* Streaming interface, used by the planner: go to these absolute step counts,
   arriving in `ticks` step-generator ticks. Called once per control period. */
void steppers_stream(const int32_t target_steps[N_AXES], uint32_t ticks);

/* One-shot relative move, for bench testing without the planner. */
void steppers_move(const float delta_mm[N_AXES], float speed_mm_s);

/* E-stop. Stops stepping at once but LEAVES THE COILS ENERGISED: this is a
   suspended robot, and disabling the drivers would drop the platform. */
void steppers_estop(void);
void steppers_clear_estop(void);
bool steppers_stopped(void);

/* Bring-up only: pulse one axis a fixed number of steps, no kinematics
   involved. Positive = the same direction a positive cable delta would give. */
void    steppers_test(int axis, int32_t delta_steps, float steps_per_s);
void    steppers_seed(const int32_t steps[N_AXES]);   /* homing: adopt without moving */
bool    steppers_busy(void);
void    steppers_wait(void);
int32_t steppers_position_steps(int axis);
uint32_t steppers_millis(void);
bool    steppers_ctrl_due(void);      /* true once per control period, self-clearing */
#endif
