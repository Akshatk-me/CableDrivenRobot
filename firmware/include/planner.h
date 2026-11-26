#ifndef PLANNER_H
#define PLANNER_H
#include <stdbool.h>
#include "steppers.h"

/* Conservative by default. Cable slack, not motor torque, is what limits
   acceleration here -- see sim/results/03b_accel_sweep.png. */
#define FEED_DEFAULT  40.0f    /* mm/s   */
#define ACCEL_DEFAULT 150.0f   /* mm/s^2 */
#define FEED_MAX     120.0f
#define ACCEL_MAX    600.0f

typedef struct { float x, y, z; } vec3;

void  planner_home(vec3 pose);                 /* declare where we are; seeds cable lengths */
bool  planner_homed(void);
void  planner_unhome(void);   /* bring-up: hand the axes back to raw stepping */
bool  planner_move_to(vec3 target, float feed);
void  planner_tick(void);                      /* call once per control period */
void  planner_abort(void);
bool  planner_moving(void);
vec3  planner_pose(void);                      /* commanded pose, right now */
void  planner_lengths(float out[N_AXES]);      /* commanded cable lengths, mm */
void  planner_set_accel(float a);
float planner_accel(void);
#endif
