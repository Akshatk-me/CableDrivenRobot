"""Motion planning: where the platform should be at each instant.

This is block 2 of docs/architecture.md. The same logic will run on the controller.

Trapezoidal velocity profile (one straight move of length D)
-------------------------------------------------------------
Speed ramps up at a constant acceleration a_max, cruises at v_max, then ramps down at a_max.
    time to reach v_max:       t_a = v_max / a_max
    distance while ramping:    d_a = v_max² / (2·a_max)   (each ramp; from s = ½·a·t²)
If 2·d_a > D the move is too short to reach v_max. The profile becomes a triangle with
peak speed v_peak = sqrt(a_max·D), found from 2 · v_peak² / (2·a_max) = D.

Acceleration jumps instantly between +a_max, 0 and −a_max (infinite jerk). That is the simplest
profile and the harshest for swing; smoother profiles (S-curve, input shaping) come in Q-D1.

Multi-point paths
-----------------
The platform stops at every waypoint, with a straight move between consecutive waypoints. Real
planners blend corners; stopping is simpler and slower, so cycle times here are conservative.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def trapezoid(distance: float, v_max: float, a_max: float):
    """Return (duration, f) where f(t) gives (s, s_dot, s_ddot) along a move of `distance` [m]."""
    t_a = v_max / a_max
    if a_max * t_a**2 >= distance:                 # 2 ramps of ½·a·t_a² cover the whole move: triangle
        t_a = np.sqrt(distance / a_max)
        v_peak, t_c = a_max * t_a, 0.0
    else:
        v_peak = v_max
        t_c = (distance - a_max * t_a**2) / v_max  # cruise time covers what the ramps don't
    T = 2 * t_a + t_c

    def f(t):
        t = np.clip(np.asarray(t, dtype=float), 0.0, T)
        s = np.empty_like(t); sd = np.empty_like(t); sdd = np.empty_like(t)
        up, cruise, down = t < t_a, (t >= t_a) & (t < t_a + t_c), t >= t_a + t_c
        s[up] = 0.5 * a_max * t[up] ** 2
        sd[up] = a_max * t[up]
        sdd[up] = a_max
        tc = t[cruise] - t_a
        s[cruise] = 0.5 * a_max * t_a**2 + v_peak * tc
        sd[cruise] = v_peak
        sdd[cruise] = 0.0
        td = T - t[down]                                   # time remaining
        s[down] = distance - 0.5 * a_max * td**2
        sd[down] = a_max * td
        sdd[down] = -a_max
        return s, sd, sdd

    return T, f


@dataclass
class Trajectory:
    t: np.ndarray   # (N,)   time [s]
    p: np.ndarray   # (N, 3) position [m]
    v: np.ndarray   # (N, 3) velocity [m/s]
    a: np.ndarray   # (N, 3) acceleration [m/s²]

    @property
    def duration(self) -> float:
        return float(self.t[-1])


def path(waypoints, v_max: float, a_max: float, dt: float = 0.002, dwell: float = 0.0) -> Trajectory:
    """Straight trapezoidal moves through `waypoints`, stopping at each.

    dwell: time held still at the first and last waypoint (e.g. gripper on / off) [s].
    """
    W = np.asarray(waypoints, dtype=float)
    ts, ps, vs, as_ = [], [], [], []
    t0 = 0.0

    def hold(point, duration):
        nonlocal t0
        n = max(int(round(duration / dt)), 0)
        if n:
            ts.append(t0 + dt * np.arange(n)); ps.append(np.tile(point, (n, 1)))
            vs.append(np.zeros((n, 3))); as_.append(np.zeros((n, 3)))
            t0 += n * dt

    hold(W[0], dwell)
    for start, end in zip(W[:-1], W[1:]):
        D = float(np.linalg.norm(end - start))
        if D == 0:
            continue
        e = (end - start) / D
        T, f = trapezoid(D, v_max, a_max)
        tt = np.arange(0.0, T, dt)
        s, sd, sdd = f(tt)
        ts.append(t0 + tt); ps.append(start + np.outer(s, e))
        vs.append(np.outer(sd, e)); as_.append(np.outer(sdd, e))
        t0 += len(tt) * dt
    hold(W[-1], dwell + dt)                       # +dt so the final point is included
    return Trajectory(np.concatenate(ts), np.vstack(ps), np.vstack(vs), np.vstack(as_))
