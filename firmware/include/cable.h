#ifndef CABLE_H
#define CABLE_H
#include <stdint.h>
#include "steppers.h"

/* Converts the cable length the GEOMETRY wants into the unstretched length the
   drum must pay out. Everything here is a placeholder until EXP-01 (Q-F1). */
void  cable_init(const float geom_len_mm[N_AXES]);
void  cable_set_target(int axis, float geom_len_mm);
/* Unstretched length for one cable, at time t_ms since cable_init(). */
float cable_spool_len_mm(int axis, uint32_t t_ms);
float cable_strain(int axis, uint32_t t_ms);
#endif
