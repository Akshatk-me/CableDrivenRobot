#include "planner.h"
#include "geom.h"
#include "cable.h"
#include <math.h>

static bool  s_homed;
static vec3  s_pose;              /* commanded pose */
static vec3  s_from, s_to;
static float s_dist, s_feed, s_accel = ACCEL_DEFAULT;
static float s_s, s_v;            /* arc length travelled, current speed */
static bool  s_moving;
static int32_t s_home_steps[N_AXES];
static float s_home_len[N_AXES];

static void lengths_to_steps(const float len_mm[N_AXES], int32_t out[N_AXES], uint32_t t_ms)
{
    for (int i = 0; i < N_AXES; i++) {
        /* Cable gets LONGER -> drum pays out -> more steps in the + direction.
           Compensation shortens the payout to cancel stretch and creep. */
        float want = len_mm[i] / (1.0f + cable_strain(i, t_ms));
        out[i] = s_home_steps[i] + (int32_t)lroundf((want - s_home_len[i]) * STEPS_PER_MM);
    }
}

void planner_home(vec3 pose)
{
    float len[N_AXES];
    if (!ik_lengths(pose.x, pose.y, pose.z, len)) return;
    for (int i = 0; i < N_AXES; i++) { s_home_len[i] = len[i]; s_home_steps[i] = 0; }
    steppers_seed(s_home_steps);
    cable_init(len);
    s_pose = pose;
    s_homed = true;
    s_moving = false;
}

bool planner_homed(void)  { return s_homed; }
void planner_unhome(void) { s_homed = false; s_moving = false; s_v = 0.0f; }
bool planner_moving(void) { return s_moving; }
vec3 planner_pose(void)   { return s_pose; }
void planner_abort(void)  { s_moving = false; s_v = 0.0f; }
float planner_accel(void) { return s_accel; }

void planner_set_accel(float a)
{
    if (a > 1.0f && a <= ACCEL_MAX) s_accel = a;
}

void planner_lengths(float out[N_AXES]) { ik_lengths(s_pose.x, s_pose.y, s_pose.z, out); }

bool planner_move_to(vec3 target, float feed)
{
    float probe[N_AXES];
    if (!s_homed) return false;
    if (!ik_in_bounds(target.x, target.y, target.z)) return false;
    if (!ik_lengths(target.x, target.y, target.z, probe)) return false;

    s_from = s_pose;
    s_to   = target;
    float dx = target.x - s_pose.x, dy = target.y - s_pose.y, dz = target.z - s_pose.z;
    s_dist = sqrtf(dx*dx + dy*dy + dz*dz);
    if (s_dist < 0.01f) return true;                 /* already there */
    s_feed = (feed > 0.1f && feed <= FEED_MAX) ? feed : FEED_DEFAULT;
    s_s = 0.0f;
    s_v = 0.0f;
    s_moving = true;
    return true;
}

/* Trapezoid, evaluated incrementally. Decelerate when the distance left is
   just enough to bleed off the current speed: v^2 / (2a). */
void planner_tick(void)
{
    const float dt = 1.0f / (float)CTRL_HZ;
    float len[N_AXES];
    int32_t steps[N_AXES];
    uint32_t t_ms = steppers_millis();

    if (s_moving) {
        float remaining = s_dist - s_s;
        float v_stop = sqrtf(2.0f * s_accel * (remaining > 0.0f ? remaining : 0.0f));
        float v_cmd = s_v + s_accel * dt;              /* try to speed up */
        if (v_cmd > s_feed)   v_cmd = s_feed;          /* cruise cap */
        if (v_cmd > v_stop)   v_cmd = v_stop;          /* braking ramp */
        s_v = v_cmd;
        s_s += s_v * dt;

        if (s_s >= s_dist || s_v < 0.05f) {            /* arrived */
            s_s = s_dist; s_v = 0.0f; s_moving = false;
            s_pose = s_to;
        } else {
            float f = s_s / s_dist;
            s_pose.x = s_from.x + (s_to.x - s_from.x) * f;
            s_pose.y = s_from.y + (s_to.y - s_from.y) * f;
            s_pose.z = s_from.z + (s_to.z - s_from.z) * f;
        }
    }

    /* Even when not moving, keep streaming: creep compensation drifts the
       commanded payout slowly, and that correction has to reach the drums. */
    if (!s_homed) return;
    if (!ik_lengths(s_pose.x, s_pose.y, s_pose.z, len)) return;
    lengths_to_steps(len, steps, t_ms);
    steppers_stream(steps, TICKS_PER_CTRL);
}
