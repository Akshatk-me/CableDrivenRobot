# Open engineering questions

Each question has an ID, the decision it informs, how we plan to answer it, and a status.
When a question is answered, fill in **Answer** with a one-line result and a link to the simulation
notebook or experiment that produced it. Don't delete answered questions; they are the project's history.

Status: `open` · `in progress` · `answered` · `dropped` (with reason)

## A. Statics — where can the robot hold the platform?

These underpin everything else.

| ID | Question | Informs | Method | Status | Answer |
|---|---|---|---|---|---|
| Q-A1 | Where can the platform be held with all 4 cables above minimum tension? | R-01 workspace | Statics sim, grid over workspace | in progress | Point-mass result with 10 mm swivel pulleys ([01](../sim/notebooks/01_statics_workspace.py)): the binding limit is the *slackest* cable, not motor torque. With 0.28 kg moving mass and T_min = 0.5 N, pulleys at 570 mm cover 49–64% of the R-01 area; at 300 mm, 100%. All heights cover 100% at T_min = 0.2 N. (Re-run after ADR-0010: the smaller 70 × 35 attachment rectangle *improved* these — they were 34–47% and 88–100% with the old 100 × 100 square.) Still needs a justified T_min (D-11). The 6-DOF check is now done — see Q-A3 ([04](../sim/notebooks/04_rigid_statics.py)). |
| Q-A2 | What are the cable tensions and holding motor torques at each point? | Spool radius, torque margin | Statics sim | in progress | Max static tension in the work area is 2–3 N, vs 28 N available (10 mm spool, 0.4 N·m, 70% margin). Holding torque is not a constraint. |
| Q-A3 | How much does the platform tilt when it hangs at points away from the centre? | D-09, attachment rectangle size | 6-DOF statics (equilibrium orientation) | answered (L3, rigid cables) | A lot: **10–25° across the R-01 area** ([04](../sim/notebooks/04_rigid_statics.py)). Four cables cannot cancel their own moments (6 equilibrium equations, 4 tensions), so the platform rotates until gravity on the centre-of-mass offset balances the leftover moment — M·g·d = 0.083 N·m against leftover moments of 0.04–0.17 N·m. Tilt is **independent of mass**, so ballast cannot fix it. What matters for R-05 is the object's sideways error: **8.7–10.0 mm** worst case with the 70 × 35 rectangle, so only 26–51% of the work area meets ±5 mm unaided. Hence ADR-0010: small non-square rectangle + firmware tilt correction. Needs L4 to confirm the magnitudes. |

## B. Moving — what happens during a move?

| ID | Question | Informs | Method | Status | Answer |
|---|---|---|---|---|---|
| Q-B1 | How do the tensions change while accelerating and braking? | — | Inverse dynamics on a planned trajectory | answered (L2) | [03](../sim/notebooks/03_inverse_dynamics.py): tensions jump at every change of acceleration, because a trapezoidal profile switches acceleration instantly. Lifting raises the margin; the start of lowering dips it. The worst moment of the edge cycle is standing still at the pick/place point, not moving. Step jumps in tension are what will excite swing (Q-C, Q-D1). |
| Q-B2 | What is the largest acceleration that keeps every cable taut? | D-06, R-06, trajectory limits | Inverse dynamics, sweep acceleration | answered (L2, point mass) | Edge cycle, v_max 0.2 m/s: at 300 mm pulleys the margin is unchanged up to 4 m/s², so statics, not acceleration, is the limit; at 570 mm it falls from 1 m/s². Above ~1 m/s² cycle time barely improves, because v_max dominates: delivery + return ≈ 7–8 s including 2 s gripper dwell. Swing (L4) will set the real acceleration limit. |
| Q-B3 | Does the required motor torque stay below the available torque at the speed it's spinning? | D-10, spool radius | Compare required torque against motor torque–speed curve | answered (L2, assumed motor curve) | Yes, with a large margin: peak 11% of available, up to 6 m/s². Peak motor speed 178 rpm at 0.2 m/s. New constraint found: 9.5 kHz step pulses per driver at 16 microsteps (≈38 kHz total), which the firmware must generate. |

## C. Oscillation — does it swing, and how much?

| ID | Question | Informs | Method | Status | Answer |
|---|---|---|---|---|---|
| Q-C1 | What are the platform's natural frequencies (swing, bounce, twist), and how do they vary across the workspace and payload? | Motion planning design | Linearise the 6-DOF model about equilibrium; eigenvalues | in progress (L3 gives 2 of the 6 modes) | Four rigid cables leave exactly two free motions; they come out at **2.4–5.8 Hz**, falling toward the edge of the work area and lower with high pulleys ([04](../sim/notebooks/04_rigid_statics.py)). Frequencies are **independent of the mass scale** (stiffness and inertia both scale with it) but fall sharply with a longer gripper drop. All the stiffness is cable tension × length-curvature — there is no gravity term, because the energy is linear in position. Bounce and sway need cable stretch: L4. |
| Q-C2 | How much overshoot and how long to settle after a typical move? | D-07 | Forward dynamics simulation | open | |
| Q-C3 | Which oscillation dominates — swinging (from the 2 unconstrained motions) or bouncing (from cable stretch)? | What to cancel | Compare mode frequencies and amplitudes | in progress | Hypothesis of pure swinging is **not supported** ([04](../sim/notebooks/04_rigid_statics.py)): neither free mode is pure. Split by kinetic energy, the slower mode (2.4–3.0 Hz) is translation-dominated and the faster (4.0–5.8 Hz) tilt-dominated, each mixing all three. Rigid cables resist pure sway and bounce, so the comparison with bouncing still needs L4. |

## D. Motion planning — can we move fast without swinging?

| ID | Question | Informs | Method | Status | Answer |
|---|---|---|---|---|---|
| Q-D1 | How do trapezoidal, S-curve and input-shaped velocity profiles compare in residual swing vs move time? | Firmware trajectory generator | Forward dynamics, same move with each profile | open | |
| Q-D2 | How sensitive is input shaping to an error in the estimated frequency? | Whether one shaper works everywhere | Sweep frequency error ±30% | open | |

## E. Design sweeps — how do design choices change A–D?

| ID | Question | Informs | Method | Status | Answer |
|---|---|---|---|---|---|
| Q-E1 | How does pulley height change workspace, tensions, swing frequency and settling? | D-02 pulley height (ADR-0008) | Re-run A–C at several heights | open | Hypothesis: taller → lower tension, slower swing |
| Q-E2 | How does the platform attachment rectangle size change tilt and twist stiffness? | Platform design | Re-run A3, C1 | answered (L3) | Two opposing effects ([04](../sim/notebooks/04_rigid_statics.py)). **Shape:** a square rectangle inside the square pulley rectangle is *singular* — the (+,−,+,−) tension couple produces no wrench at all (σ₁/σ₄ = 1484 with 10 mm wheels, exactly singular with point pulleys), and only 31% of the work area even converges. **Size:** the uncancelled moment, and so the object error, grows with it — 70 × 35 gives 9.9 mm, 140 × 70 gives 51.5 mm. So the choice is *small and non-square*: ADR-0010. |
| Q-E3 | How far below the attachment plane should the payload hang? | Gripper mount | Re-run A3, C1 | answered (L3) | **As little as possible** ([04](../sim/notebooks/04_rigid_statics.py)). A longer drop cuts the tilt angle (15° → 4° over 55 → 275 mm) but puts the object on a longer lever, and for the 70 × 35 rectangle the lever wins: object error grows 3.6 → 15.3 mm while the free mode slows 3.0 → 1.1 Hz, which also hurts D-07. Both effects favour a short drop. The trade is per-geometry: with a larger rectangle the error has a shallow minimum part-way out instead. |
| Q-E4 | What spool radius best trades torque margin against speed? | Spool design | Re-run B3 at several radii | open | |
| Q-E5 | Would ballast mass on the platform enlarge the taut region enough to justify the extra inertia? | D-11, platform mass | Statics: slack margin scales linearly with weight; then check Q-B3 | in progress | Statics ([02](../sim/notebooks/02_statics_sensitivity.py)): margin is exactly proportional to mass, so mass needed = T_min / (worst margin per kg). The empty return trip (0.18 kg) is the binding case. Ballast needed (re-run after ADR-0010; roughly half what the old square platform needed): at 300 mm, 0 / 0 / 0.09 kg for T_min 0.2 / 0.3 / 0.5 N; at 550 mm, 0.01 / 0.11 / 0.30 kg. Cost of mass still to check in dynamics (Q-B3). **L3 adds a limit**: tilt and the free-mode frequencies are independent of mass, so ballast buys slack margin only — it cannot reduce the Q-A3 tilt error. |
| Q-E6 | What minimum cable tension do we actually need (sag, staying on pulleys, braid stiffness at low load)? | D-11 | Sag calculation + EXP-01 at low loads | open | |

## F. Model trust — can we believe the simulation?

| ID | Question | Informs | Method | Status | Answer |
|---|---|---|---|---|---|
| Q-F1 | What is the cable's axial stiffness EA? | `params.yaml` | `EXP-01` cable stretch test | open | |
| Q-F2 | What is the damping of the real system? | `params.yaml` | `EXP-04` settling video, fit decay | open | |
| Q-F3 | Does the forward-dynamics model predict the measured settling within 25%? | Trust in C and D results | Compare `EXP-04` with sim | open | |
| Q-F4 | Is the simulation converged in time step? | Trust | Halve max step; results change < 1% | in progress | L2: slack margin identical at dt = 5, 2.5, 1.25 ms (acceleration is analytic). Peak torque changes ~2% per halving (numerical derivative across acceleration jumps); immaterial at ~10% of available. Recheck for L4. |
| Q-F5 | Does the swivel pulley turn to face the cable at the lowest tensions we run (~0.2–0.5 N)? | ADR-0009, D-11 | Bench test: one swivel pulley, cable at 0.2 N swept through ±36° in plan; record lag angle | open | |
| Q-F6 | How much cable-length error comes from the pulley wheel, and must the controller model it? | R-05, firmware IK | Compare wheel model with straight-line model across the work area | answered | Yes. With a 10 mm wheel, ignoring it gives errors up to 16 mm that homing can't remove (ADR-0009). IK on the controller must use the wheel model. |
