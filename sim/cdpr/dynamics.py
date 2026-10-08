"""L2 — Inverse dynamics: point-mass platform, rigid cables, following a planned trajectory.

Question it answers (Q-B1–Q-B3): while the platform follows a planned motion, what tension must
each cable carry, does any cable go slack, and can each motor supply the torque at its speed?

"Inverse" means: the motion is given, and we compute the forces needed to produce it.
(Forward dynamics, L4, does the opposite: forces given, motion computed.)

Steps, for each time sample:
1. Cable tensions. Newton's 2nd law for a point mass gives U @ T = m*(a + (0, 0, g)): the statics
   problem with the weight replaced by a "required force" (see statics.py). Same solver, same
   slack margin.
2. Cable speed and acceleration. Cable lengths L(t) come from kinematics at each sample; their
   time derivatives L_dot, L_ddot are taken numerically (np.gradient).
3. Motor speed. A spool of radius r_s reels cable in at r_s·omega, so omega = |L_dot| / r_s.
4. Motor torque. Let positive spool angle theta reel cable in, so L_dot = −r_s·theta_dot.
   The rotor (inertia J) obeys  J·theta_ddot = tau − r_s·T   (motor torque minus cable torque).
   With theta_ddot = −L_ddot / r_s:
       tau = r_s·T − J·L_ddot / r_s
5. Margin. Compare |tau| with the torque the motor can give at that speed (ADR-0005), and
   with the design margin D-10.

Assumptions
-----------
- Point mass: moments ignored (ADR-0002); the platform doesn't swing or tilt.
- Rigid cables: the platform follows the trajectory exactly. Swing and bounce need L4.
- Tension distribution: of the many tension sets that produce the required force, we take the
  smallest-norm set that keeps every cable ≥ min_tension. In the real robot the split is set by
  cable stretch and by how the commanded lengths pre-tension the cables, so this is the best case
  for slack, not a prediction. The slack margin (best achievable minimum tension) is exact for
  this model whatever split the hardware ends up with.
- Spool inertia ignored next to the rotor (a 10 g, 10 mm spool has ~5e-7 kg·m², ~10% of the rotor).
- Pulley friction and swivel friction ignored.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from . import kinematics, statics
from .params import Params
from .trajectory import Trajectory


@dataclass
class InverseDynamics:
    traj: Trajectory
    L: np.ndarray              # (N, 4) cable lengths [m]
    L_dot: np.ndarray          # (N, 4) [m/s]
    L_ddot: np.ndarray         # (N, 4) [m/s²]
    tension: np.ndarray        # (N, 4) chosen tensions [N] (see run() for the slack case)
    margin: np.ndarray         # (N,)   best achievable minimum tension [N]
    motor_rpm: np.ndarray      # (N, 4)
    torque_required: np.ndarray   # (N, 4) [N·m], positive = reel-in direction
    torque_available: np.ndarray  # (N, 4) [N·m]
    step_rate: np.ndarray      # (N, 4) step pulses per second each driver needs

    @property
    def torque_ratio(self) -> np.ndarray:
        """|required| / available. Above the D-10 margin (0.7) the design rule is broken; above 1, steps are lost."""
        with np.errstate(divide="ignore"):
            return np.abs(self.torque_required) / self.torque_available


def run(traj: Trajectory, prm: Params, microsteps: int = 16, full_steps: int = 200) -> InverseDynamics:
    N = len(traj.t)
    L = np.array([kinematics.cable_lengths(traj.p[k], prm) for k in range(N)])
    L_dot = np.gradient(L, traj.t, axis=0)
    L_ddot = np.gradient(L_dot, traj.t, axis=0)

    tension = np.empty((N, 4))
    margin = np.empty(N)
    for k in range(N):
        margin[k] = statics.best_slack_margin(traj.p[k], prm, traj.a[k])
        # If no set keeps every cable >= min_tension, use the set that keeps the slackest cable as
        # tight as possible (its minimum equals the margin). A negative entry means that cable
        # would have to push: the platform cannot follow this trajectory.
        t_floor = min(prm.min_tension, margin[k] - 1e-9)
        tension[k] = statics.solve_tensions(traj.p[k], replace(prm, min_tension=t_floor), traj.a[k]).tensions

    rs = prm.spool_radius
    omega = np.abs(L_dot) / rs                                 # rad/s
    rpm = omega * 60 / (2 * np.pi)
    tau = rs * tension - prm.rotor_inertia * L_ddot / rs
    steps_per_rev = full_steps * microsteps
    return InverseDynamics(traj, L, L_dot, L_ddot, tension, margin, rpm, tau,
                           prm.available_torque(rpm), omega / (2 * np.pi) * steps_per_rev)
