"""Checks on the swivel-pulley geometry (ADR-0009)."""

from dataclasses import replace

import numpy as np
import pytest

from cdpr import kinematics
from cdpr.params import load

PRM = load()
POINTS = [[0.0, 0.0, 0.2], [0.15, -0.12, 0.1], [-0.17, 0.17, 0.2], [0.05, 0.16, 0.12]]


@pytest.mark.parametrize("p", POINTS)
def test_zero_radius_is_point_pulley(p):
    # With r = 0 the wheel shrinks to the axis point, so length = straight distance to D.
    prm = replace(PRM, pulley_radius=0.0)
    g = kinematics.geometry(np.array(p), prm)
    assert g.length == pytest.approx(np.linalg.norm(g.attach - prm.pulley_points, axis=1))
    assert g.exit == pytest.approx(prm.pulley_points)


@pytest.mark.parametrize("p", POINTS)
def test_exit_point_is_on_the_wheel_and_tangent(p):
    # E lies on the wheel circle (distance r from the centre M), and the straight cable E→P is
    # perpendicular to the radius M→E: that is what "leaves along the tangent" means.
    g = kinematics.geometry(np.array(p), PRM)
    r = PRM.pulley_radius
    d = g.attach - PRM.pulley_points
    e_h = d * [1, 1, 0] / np.hypot(d[:, 0], d[:, 1])[:, None]
    M = PRM.pulley_points + r * e_h
    assert np.linalg.norm(g.exit - M, axis=1) == pytest.approx(np.full(4, r))
    assert np.einsum("ij,ij->i", g.exit - M, g.attach - g.exit) == pytest.approx(np.zeros(4), abs=1e-12)


@pytest.mark.parametrize("p", POINTS)
def test_length_gradient_is_minus_cable_direction(p):
    # Moving the platform by dp changes cable length by -u·dp, where u is the straight segment's
    # direction toward the pulley. The wrapped arc adjusts, but to first order only the straight
    # part matters. Checked by finite differences.
    p = np.array(p)
    u = kinematics.cable_directions(p, PRM)
    h = 1e-6
    for k in range(3):
        dp = np.zeros(3); dp[k] = h
        num = (kinematics.cable_lengths(p + dp, PRM) - kinematics.cable_lengths(p - dp, PRM)) / (2 * h)
        assert num == pytest.approx(-u[:, k], abs=1e-6)
