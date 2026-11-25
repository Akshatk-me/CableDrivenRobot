#include "cable.h"
#include <math.h>

/* ---------------------------------------------------------------------------
 * PLACEHOLDER cable model. Two terms, both measured by EXP-01 / Q-F1 later.
 *
 * 1. Elastic.  eps_e = T / EA.  EA = 3000 N is the `assumed` value already in
 *    sim/params.yaml. At a 2 N working tension that is 0.067 %: 0.6 mm on a
 *    900 mm cable.
 *
 * 2. Creep.  Braided UHMWPE ("Dyneema", and most Indian-market PE braid is
 *    UHMWPE whatever the spool says) creeps under steady load, logarithmically
 *    in time. Typical figures for 4- and 8-strand braid at roughly a tenth of
 *    breaking load: 0.1-0.3 % per decade of time. 0.2 % is used here.
 *
 *    eps_c(t) = CREEP_PER_DECADE * log10(1 + t / T0)
 *
 *    Over an hour that is 0.36 %, which on a 900 mm cable is 3.2 mm -- most of
 *    the +-5 mm R-05 budget, and far bigger than the elastic term. Treat the
 *    number as a guess with the right order of magnitude, not as data.
 *
 * NOT modelled: constructional stretch, the 1-3 % a new braid gives up the
 * first few times it is loaded. That is permanent, it dwarfs both terms above,
 * and the fix is mechanical: pre-stretch every cable at 2-3x working tension
 * for a few minutes BEFORE you home. Otherwise your first hour of running is
 * all bedding-in and no model will track it.
 * ------------------------------------------------------------------------ */
#define EA_N               3000.0f
#define NOMINAL_TENSION_N     2.0f   /* until the statics solve or a load cell says otherwise */
#define CREEP_PER_DECADE     0.002f
#define CREEP_T0_MS        60000.0f

static float g_geom[N_AXES];

void cable_init(const float geom_len_mm[N_AXES])
{
    for (int i = 0; i < N_AXES; i++) g_geom[i] = geom_len_mm[i];
}

void cable_set_target(int axis, float geom_len_mm) { g_geom[axis] = geom_len_mm; }

float cable_strain(int axis, uint32_t t_ms)
{
    (void)axis;                       /* same tension assumed on all four for now */
    float eps_e = NOMINAL_TENSION_N / EA_N;
    float eps_c = CREEP_PER_DECADE * log10f(1.0f + (float)t_ms / CREEP_T0_MS);
    return eps_e + eps_c;
}

/* A cable of unstretched length L sits at L*(1+eps) once loaded, so to put the
   attachment point where the geometry wants it, pay out less than the
   geometric length. */
float cable_spool_len_mm(int axis, uint32_t t_ms)
{
    return g_geom[axis] / (1.0f + cable_strain(axis, t_ms));
}
