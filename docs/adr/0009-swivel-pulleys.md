# ADR-0009: Swivel pulleys at the top corners

- **Status:** accepted
- **Date:** 2026-10-08
- **Related:** R-01, R-05, D-13, Q-A1, Q-F5, Q-F6, assumption S4

## Context

Each cable runs vertically up a corner upright, turns at the top, and goes down to the platform.
Seen from above, the cable from corner 1 points anywhere between 9° and 81° from the x axis as the
platform covers the R-01 work area (the diagonal is 45°). Its angle below horizontal ranges over
9.7°–65.3° with pulleys at 300 mm, and 32.2°–78.9° at 570 mm.

A wheel only guides a cable that stays in the wheel's own plane. The simulation had treated each pulley
as a fixed point (S4), which says nothing about whether real hardware can follow these directions.

## Options considered

| Option | Pros | Cons |
|---|---|---|
| A. Fixed wheel aimed along the diagonal | Simplest mount | Cable leaves the wheel plane by up to 36°: rubs the flange or derails |
| B. Smooth eyelet (ring or bushing) | Exit point truly fixed, matches the point model; trivial to make | Sliding friction on every move; braid wears; friction varies with wrap angle |
| C. Swivel pulley: wheel on a vertical pivot, pivot axis on the incoming cable | Rolling contact, low friction; follows any direction in plan | Exit point moves around the wheel; IK must model the wheel; swivel needs enough cable tension to turn |

## Decision

Option C. The swivel axis must coincide with the incoming vertical cable, so that swivelling doesn't
change the length of cable below the wheel.

## Consequences

- Kinematics now models the wheel (`sim/cdpr/kinematics.py`): cable length = wrapped arc + straight
  tangent segment, and the cable pulls from the tangent point, not the axis.
- **The controller must use this model.** Ignoring the 10 mm wheel and using straight-line distances
  to the axis gives cable-length errors of 8–28 mm. Homing removes only the constant part; the part that
  varies across the work area is up to 16 mm per cable, more than R-05's ±5 mm. (Assumed radius;
  re-run once D-13 is measured.)
- The tangent points sit inside the axis points, so the effective frame is slightly smaller:
  the worst-case slack margin per kg drops about 15–17% compared with point pulleys.
- Risk: at our low tensions (a few tenths of a newton on the slackest cable) swivel friction may stop
  the wheel turning to face the cable. The model assumes a frictionless swivel. Tracked as Q-F5.
- Wrong if: a swivel fails to follow the cable in the bench test (Q-F5), in which case revisit Option B.
