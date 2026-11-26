#include "geom.h"
#include <math.h>

#define PI_F 3.14159265358979f

static const float PX[N_AXES] = { -PULLEY_XY, +PULLEY_XY, +PULLEY_XY, -PULLEY_XY };
static const float PY[N_AXES] = { -PULLEY_XY, -PULLEY_XY, +PULLEY_XY, +PULLEY_XY };
static const float BX[N_AXES] = { -ATTACH_X,  +ATTACH_X,  +ATTACH_X,  -ATTACH_X  };
static const float BY[N_AXES] = { -ATTACH_Y,  -ATTACH_Y,  +ATTACH_Y,  +ATTACH_Y  };

bool ik_in_bounds(float x, float y, float z)
{
    return fabsf(x) <= LIM_XY && fabsf(y) <= LIM_XY && z >= LIM_Z_MIN && z <= LIM_Z_MAX;
}

bool ik_lengths(float x, float y, float z, float out_mm[N_AXES])
{
    const float r = WHEEL_R;
    for (int i = 0; i < N_AXES; i++) {
        /* attachment point in the world; platform assumed level for now.
           ADR-0010's tilt pre-compensation goes here once the 6-DOF solve is
           on board -- until then the commanded pose is the level-platform pose. */
        float dx = (x + BX[i]) - PX[i];
        float dy = (y + BY[i]) - PY[i];
        float w  = z - PULLEY_Z;                  /* height relative to D, negative below */
        float u  = sqrtf(dx * dx + dy * dy);      /* horizontal distance from the axis */
        if (u <= r + 0.5f) return false;          /* attachment inside the wheel: unreachable */

        float d = sqrtf((u - r) * (u - r) + w * w);   /* |P - M| */
        if (d <= r) return false;
        float freelen = sqrtf(d * d - r * r);                      /* straight run */
        float theta   = atan2f(w, u - r) + acosf(r / d);           /* where it leaves the wheel */
        out_mm[i] = r * (PI_F - theta) + freelen;           /* arc + straight */
    }
    return true;
}
