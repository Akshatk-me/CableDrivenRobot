"""Checks on the trajectory generator and inverse dynamics (L2)."""

import numpy as np
import pytest

from cdpr import dynamics, statics, trajectory
from cdpr.params import load

PRM = load()


@pytest.mark.parametrize("D, v, a", [(0.3, 0.2, 1.0), (0.05, 0.2, 1.0), (0.1, 0.5, 2.0)])
def test_trapezoid_covers_distance_within_limits(D, v, a):
    T, f = trajectory.trapezoid(D, v, a)
    t = np.linspace(0, T, 4001)
    s, sd, sdd = f(t)
    assert s[0] == pytest.approx(0) and s[-1] == pytest.approx(D)
    assert sd.max() <= v + 1e-12 and np.abs(sdd).max() <= a + 1e-12
    assert sd[0] == pytest.approx(0) and sd[-1] == pytest.approx(0, abs=1e-9)
    # Integrating the speed must give back the distance.
    assert np.trapezoid(sd, t) == pytest.approx(D, rel=1e-4)


def test_at_rest_dynamics_equals_statics():
    # With zero acceleration, the tension needed is the static tension and the torque is r_s * T.
    p = np.array([0.1, -0.05, 0.15])
    tr = trajectory.path([p, p], v_max=0.1, a_max=1.0, dwell=0.1)
    res = dynamics.run(tr, PRM)
    T_static = statics.solve_tensions(p, PRM).tensions
    assert res.tension[0] == pytest.approx(T_static)
    assert res.torque_required[0] == pytest.approx(PRM.spool_radius * T_static)


def test_upward_acceleration_raises_tension():
    # Accelerating up needs more total upward force than gravity alone: m*(g + a).
    p = np.array([0.0, 0.0, 0.15])
    still = statics.solve_tensions(p, PRM).tensions.sum()
    up = statics.solve_tensions(p, PRM, accel=[0, 0, 2.0]).tensions.sum()
    assert up / still == pytest.approx((PRM.g + 2.0) / PRM.g)


def test_falling_faster_than_gravity_is_impossible():
    # Cables only pull up-ish; they cannot make the platform accelerate down faster than g.
    p = np.array([0.0, 0.0, 0.15])
    assert statics.best_slack_margin(p, PRM, accel=[0, 0, -1.2 * PRM.g]) < 0
