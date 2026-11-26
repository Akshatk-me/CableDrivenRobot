#ifndef GEOM_H
#define GEOM_H
#include <stdbool.h>
#include "steppers.h"

/* World frame: origin at the centre of the base, z up, millimetres.
   Cables 1..4 counter-clockwise from the (-x,-y) corner, as sim/params.yaml. */

/* Swivel-axis points D_i: where the rising cable first touches the wheel. From
   hardware/CAD/cdpr_frame_v2/frame_v2.py -- axes at +-225, wheel centre H=300.
   MEASURE these once the plate is drilled and put the real numbers here. */
#define PULLEY_XY   225.0f
#define PULLEY_Z    300.0f

/* Attachment rectangle, 70 x 35 (ADR-0010 / D-03), in the platform frame. */
#define ATTACH_X     35.0f
#define ATTACH_Y     17.5f

/* Cable centreline radius on the wheel. The CAD says 13.25; sim/params.yaml
   still says 10 (D-13 is open). The hardware wins. */
#define WHEEL_R      13.25f

/* Soft workspace box, checked before any move is accepted. */
#define LIM_XY      175.0f
#define LIM_Z_MIN    30.0f
#define LIM_Z_MAX   260.0f

/* Inverse kinematics for a level platform, matching sim/cdpr/kinematics.py:
   the cable wraps the wheel and leaves on a tangent, so
   L = r*wrap + sqrt(d^2 - r^2), not the straight line to the axis.
   Returns false if the pose is unreachable (attachment inside a wheel). */
bool ik_lengths(float x, float y, float z, float out_mm[N_AXES]);

/* Is this pose inside the soft limits? */
bool ik_in_bounds(float x, float y, float z);
#endif
