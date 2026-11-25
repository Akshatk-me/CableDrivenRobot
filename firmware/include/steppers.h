#ifndef STEPPERS_H
#define STEPPERS_H
#include <stdint.h>
#include <stdbool.h>

#define N_AXES 4
#define ISR_HZ 20000u                 /* step-generator tick; also the max step rate */

/* Geometry, from sim/params.yaml and hardware/CAD/cdpr_frame_v2.
   drum_R_eff = 9.85 mm is the CABLE CENTRELINE radius on the winch drum, not
   the drum OD: see cdpr_swivel_pulley.py. Re-measure it on the built drum. */
#define DRUM_R_EFF_MM   9.85f
#define FULL_STEPS_REV  200
#define MICROSTEPS      16            /* DRV8825 MODE2 high, MODE1/MODE0 low */
#define STEPS_PER_MM    ((FULL_STEPS_REV * MICROSTEPS) / (2.0f * 3.14159265f * DRUM_R_EFF_MM))

void steppers_init(void);
void steppers_enable(bool on);        /* ~ENABLE is active low and shared by all four */
/* Start a coordinated move: every axis starts and finishes together, and the
   fastest axis runs at speed_mm_s. Lengths are CABLE PAYOUT: + lets cable out. */
void steppers_move(const float delta_mm[N_AXES], float speed_mm_s);
bool steppers_busy(void);
void steppers_wait(void);
int32_t steppers_position_steps(int axis);
uint32_t steppers_millis(void);   /* since steppers_init() */
#endif
