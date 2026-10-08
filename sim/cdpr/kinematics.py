"""L0 — Kinematics: geometry only, no forces.

Question it answers: for a platform at position p (and orientation R), how long is each cable,
and in which direction does each cable pull the platform?

Geometry of one cable with a swivel pulley (ADR-0009)
-----------------------------------------------------
Build it up in order:

1. The cable comes up vertically from the motor, along the frame upright.
2. The pulley's swivel axis is that same vertical line. D_i is the point on the axis where the
   cable first touches the wheel. D_i is fixed in the world: it doesn't move when the pulley swivels.
   (params.yaml: frame.pulley_axis_points.)
3. The wheel (radius r) swivels about the axis until the platform attachment point lies in the
   wheel's plane. So the wheel plane is the vertical plane through the axis and the attachment point.
4. Work in that plane with 2-D coordinates (u, w):
       u = horizontal distance from the axis, toward the attachment point
       w = height relative to D
   D is at (0, 0). The wheel centre M is at (r, 0): the vertical incoming cable touches the wheel's
   near side at D. The attachment point P is at (u_P, w_P).
5. The cable wraps over the top of the wheel and leaves along the tangent from the wheel to P.
       d       = |P − M| = sqrt((u_P − r)² + w_P²)
       free    = sqrt(d² − r²)                    straight length from the wheel to P
       phi     = atan2(w_P, u_P − r)              direction from M to P
       theta   = phi + acos(r / d)                angle on the wheel where the cable leaves it
       wrap    = π − theta                        angle wrapped, measured from D (at angle π)
   Cable length from D to the platform = r·wrap + free.
   The length below D (down to the spool) is constant, so homing absorbs it.
6. Exit point E (where the cable leaves the wheel), back in 3-D:
       E = D + r·(1 + cos theta)·e_h + r·sin theta·e_z
   where e_h is the horizontal unit vector from the axis toward P, and e_z points up.
   The cable pulls the platform along u = (E − P) / |E − P|.

With r = 0 this reduces exactly to the point-pulley model: E = D and L = |P − D|.

Assumptions: the swivel turns freely (no friction), so the wheel plane always contains P; the
incoming cable runs exactly along the swivel axis; the cable is straight between E and P (no sag).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .params import Params


@dataclass
class CableGeometry:
    attach: np.ndarray    # (4, 3) attachment points P_i in the world frame
    exit: np.ndarray      # (4, 3) points E_i where each cable leaves its pulley wheel
    length: np.ndarray    # (4,)  cable length from D_i to P_i (wrapped arc + straight part)
    wrap: np.ndarray      # (4,)  wrap angle on each wheel [rad]


def geometry(p: np.ndarray, prm: Params, R: np.ndarray | None = None) -> CableGeometry:
    R = np.eye(3) if R is None else R
    r = prm.pulley_radius
    P = p + prm.attach_points @ R.T                  # (4, 3): row i is p + R @ b_i
    D = prm.pulley_points
    d = P - D
    u_P = np.hypot(d[:, 0], d[:, 1])                  # horizontal distance from swivel axis
    w_P = d[:, 2]
    if np.any(u_P <= r):
        raise ValueError("Attachment point is within one wheel radius of a swivel axis.")
    e_h = np.column_stack([d[:, 0] / u_P, d[:, 1] / u_P, np.zeros(4)])
    e_z = np.array([0.0, 0.0, 1.0])

    dist = np.hypot(u_P - r, w_P)
    free = np.sqrt(dist**2 - r**2)
    theta = np.arctan2(w_P, u_P - r) + np.arccos(r / dist)
    wrap = np.pi - theta
    E = D + (r * (1 + np.cos(theta)))[:, None] * e_h + (r * np.sin(theta))[:, None] * e_z
    return CableGeometry(P, E, r * wrap + free, wrap)


def cable_lengths(p: np.ndarray, prm: Params, R: np.ndarray | None = None) -> np.ndarray:
    """Cable lengths [m], shape (4,). This is the inverse kinematics the controller runs."""
    return geometry(p, prm, R).length


def cable_directions(p: np.ndarray, prm: Params, R: np.ndarray | None = None) -> np.ndarray:
    """Unit vectors along each straight cable segment, from the platform toward the pulley, shape (4, 3)."""
    g = geometry(p, prm, R)
    v = g.exit - g.attach
    return v / np.linalg.norm(v, axis=1, keepdims=True)
