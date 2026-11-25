# ADR-0010: The attachment rectangle is small and not square, and firmware corrects the tilt

- **Status:** proposed
- **Date:** 2026-10-29
- **Supersedes:** the 100 × 100 mm square attachment rectangle of ADR-0002 (the corner-attachment
  decision itself stands; only its shape, size and the claim about tilt resistance change)
- **Related:** D-03, D-04, D-09, R-05, Q-A3, Q-C1, Q-C3, Q-E2, Q-E3
- **Evidence:** [`sim/notebooks/04_rigid_statics.py`](../../sim/notebooks/04_rigid_statics.py),
  `sim/cdpr/rigid.py`, `sim/tests/test_rigid.py`

## Context

ADR-0002 chose to attach the four cables to the platform's corners rather than to one central
point, on the grounds that "cables resist tilt and twist". The first 6-DOF statics model (L3) says
that reasoning is wrong, in two separate ways.

**1. Four cables cannot cancel their own moments.** Equilibrium needs six equations satisfied —
three of force, three of moment — and there are only four tensions. Away from the workspace centre
no tension set satisfies all six with the platform level, so the platform rotates until gravity
acting on the centre of mass (which hangs below the attachment plane) balances the leftover moment.
The cables do not resist tilt; gravity does, and weakly: M·g·d = 0.083 N·m against leftover moments
of 0.04–0.17 N·m. Measured tilts across the R-01 work area are 10°–30°.

**2. A square attachment rectangle inside the square pulley rectangle is singular.** The
"tighten one diagonal pair, slacken the other" tension couple then produces no force *and* no
moment. The four cables span only three dimensions of wrench, so the tensions needed to balance a
moment are amplified without limit: σ₁/σ₄ ≈ 1484 with 10 mm swivel wheels, and **exactly** singular
with ideal point pulleys. Only 31% of work-area points converge to a taut solution at all, and the
tension split in that direction is set by cable stretch rather than by the commanded lengths.

Both effects are geometric. Neither depends on the cable stiffness EA (still unmeasured, Q-F1), and
no control law removes them.

## Options considered

| Option | σ₁/σ₄ | converged & taut | worst object error | Verdict |
|---|---|---|---|---|
| A. 100 × 100 square (ADR-0002) | 1484 | 31% | 26.0 mm | Near-singular; tilt and tensions not determinable |
| B. 200 × 200 square | 467 | — | — | Still square, still ill-conditioned |
| C. 140 × 70 (2:1) | 46 | 100% | 51.5 mm | Best conditioned, worst accuracy |
| **D. 70 × 35 (2:1)** | **92** | **100%** | **9.9 mm** | **Chosen** |
| E. Central attachment (ADR-0002 option A) | ∞ | — | ~0 | Removes the tilt error entirely; leaves twist wholly unresisted |
| F. 8 × 4 — effectively central | 801 | 100% | 4.4 mm | Meets R-05 on tilt alone, but no budget left and ill-conditioned |

The uncancelled moment grows with the size of the attachment rectangle, while the conditioning
improves with its size and with breaking its symmetry. Those pull in opposite directions, so the
choice is the *small non-square* corner of the trade, not the large one.

## Decision

1. The attachment rectangle is **70 × 35 mm (2:1)** — deliberately not square, and deliberately
   small. This replaces ADR-0002's 100 × 100 mm square (D-03).
2. The payload hangs **as close to the attachment plane as the hardware allows** (D-04). A longer
   drop reduces the tilt *angle* but lengthens the lever to the object, which for this geometry
   makes the position error worse and slows the free modes as well (Q-E3).
3. The remaining tilt error (8.7–10.0 mm worst case, against R-05's ±5 mm) is **corrected in
   firmware**: the controller runs the 6-DOF equilibrium solve and pre-compensates the commanded
   position, rather than assuming the platform is level.
4. ADR-0002's claim that corner attachment resists tilt and twist is **withdrawn**. Corner
   attachment is retained for its twist resistance only.

## Consequences

- **The controller gains real work.** Inverse kinematics can no longer assume a level platform: it
  must solve for the equilibrium pose and compensate. That is heavier than the wheel-model
  correction ADR-0009 already requires, and it makes R-05 depend on model accuracy — which
  Q-F1 and Q-F3 have not yet validated. This is the main risk accepted here.
- Tilt and the free-mode frequencies are **independent of mass** (`test_rigid.py`), so ballast
  (Q-E5) cannot reduce the tilt error. It remains available for slack margin only.
- The smaller rectangle **enlarges** the taut workspace, a welcome side effect: re-running Q-A1 gives
  49–64% of the R-01 area above T_min = 0.5 N at 570 mm pulleys, up from 34–47%, and 100% at 300 mm.
  The ballast Q-E5 would need roughly halves (0.30 kg instead of 0.43 kg at 550 mm, T_min = 0.5 N).
- The platform plate becomes small (70 × 35 mm), which constrains where the electromagnet and its
  wiring can mount. Check against the gripper design before accepting this ADR.
- Tensions remain usable: conditioning 92 is well clear of the singular case, and L1's slack margin
  (which needs no 6-DOF model) is unaffected as a feasibility test.
- **Wrong if:** L4 with elastic cables gives materially different tilts — the moment-balance
  argument should be independent of the cable model, but the magnitudes are not yet confirmed; or
  the firmware correction cannot be made accurate enough to meet R-05, in which case option E
  (central attachment) is the fallback and should get its own ADR.

## Still open

- `wrench_conditioning` should be checked for any future change to the platform or pulley geometry;
  `test_rigid.py::test_square_attachment_rectangle_is_near_singular` guards against a silent
  return to a square.
- The 6-DOF tilt map needs re-running once D-13 (wheel radius) and the platform mass are measured.
