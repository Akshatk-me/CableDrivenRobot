"""Sanity checks for L3 (sim/cdpr/rigid.py), with answers known independently of the code.

The important ones are the cross-checks: the geometric wrench matrix against the length Jacobian,
L3's tensions at the centre against L1's point-mass answer, and the reduced stiffness used for the
mode frequencies against a finite-difference of the potential energy on the constraint manifold.
"""

import numpy as np
import pytest

from cdpr import rigid, statics
from cdpr.params import load

PRM = load()
CENTRE = np.array([0.0, 0.0, 0.2])
OFF = [[0.05, 0.0, 0.15], [0.1, 0.08, 0.15], [-0.12, 0.09, 0.12]]


# --------------------------------------------------------------------------- mass properties


def test_com_offset_by_hand():
    # (0.08*0 + 0.1*(-0.030) + 0.1*(-0.055)) / 0.28
    assert PRM.com_offset[:2] == pytest.approx([0.0, 0.0])
    assert PRM.com_offset[2] == pytest.approx(-0.0085 / 0.28)


def test_inertia_by_hand():
    a, b = PRM.plate_size
    z = PRM.component_heights - PRM.com_offset[2]
    off = float(PRM.component_masses @ z**2)
    I = PRM.inertia_about_com
    assert I[0, 0] == pytest.approx(PRM.plate_mass * b**2 / 12 + off)
    assert I[1, 1] == pytest.approx(PRM.plate_mass * a**2 / 12 + off)
    assert I[2, 2] == pytest.approx(PRM.plate_mass * (a**2 + b**2) / 12)
    assert I[1, 1] > I[0, 0]            # the plate is longer in x, so it is harder to turn about y


def test_component_masses_add_up_to_moving_mass():
    assert PRM.component_masses.sum() == pytest.approx(PRM.moving_mass)


# ------------------------------------------------------------------- the two force formulations


@pytest.mark.parametrize("p", [CENTRE] + OFF)
def test_wrench_matrix_is_minus_jacobian_transpose(p):
    # Lengthening cable i by dl under tension T does work -T*dl on the platform, so the generalised
    # cable force is -J^T T. The geometric wrench matrix [u ; r x u] must therefore equal -J^T.
    pose = rigid.level_pose(np.asarray(p, float), PRM)
    A = rigid.wrench_matrix(pose, PRM)
    J = rigid.length_jacobian(pose, PRM)
    assert A == pytest.approx(-J.T, abs=1e-8)


# -------------------------------------------------------------------------- symmetry at the centre


def test_level_at_the_centre():
    # The validation case named in docs/simulation-plan.md for L3.
    eq = rigid.equilibrium(CENTRE, PRM)
    assert eq.converged and eq.stable and eq.taut
    assert eq.tilt_deg == pytest.approx(0.0, abs=1e-6)
    assert eq.twist_deg == pytest.approx(0.0, abs=1e-6)
    assert eq.payload_xy_error(PRM) == pytest.approx(0.0, abs=1e-9)


def test_centre_tensions_equal_and_match_point_mass_statics():
    # Cross-layer check: at the centre the moments cancel with equal tensions, so the 6-DOF answer
    # must reduce to L1's point-mass answer.
    eq = rigid.equilibrium(CENTRE, PRM)
    assert eq.tensions == pytest.approx(np.full(4, eq.tensions[0]))
    assert eq.tensions == pytest.approx(statics.solve_tensions(CENTRE, PRM).tensions)


# ---------------------------------------------------------------------- the solution really solves


@pytest.mark.parametrize("p", OFF)
def test_cable_lengths_are_exactly_the_commanded_ones(p):
    p = np.asarray(p, float)
    eq = rigid.equilibrium(p, PRM)
    assert eq.converged
    assert rigid.cable_lengths(eq.pose, PRM) == pytest.approx(rigid.commanded_lengths(p, PRM), abs=1e-12)


@pytest.mark.parametrize("p", OFF)
def test_forces_and_moments_balance(p):
    eq = rigid.equilibrium(np.asarray(p, float), PRM)
    A = rigid.wrench_matrix(eq.pose, PRM)
    assert A @ eq.tensions == pytest.approx(rigid.gravity_wrench(PRM), abs=1e-6)


@pytest.mark.parametrize("p", OFF)
def test_equilibrium_is_a_minimum_not_just_stationary(p):
    # Walk along both free directions and check the centre of mass really is at its lowest. This is
    # the check that a root-find would pass at a saddle and this solver must not.
    p = np.asarray(p, float)
    eq = rigid.equilibrium(p, PRM)
    l_cmd = rigid.commanded_lengths(p, PRM)
    N = rigid.null_basis(rigid.length_jacobian(eq.pose, PRM))
    z0 = eq.pose.p[2]
    for k in range(2):
        for h in (-0.02, 0.02):
            s = np.zeros(2)
            s[k] = h
            moved = rigid.project_onto_lengths(rigid.perturb(eq.pose, N @ s), l_cmd, PRM)
            assert moved.p[2] > z0 + 1e-9
    assert eq.stable


# ------------------------------------------------------------- the stiffness behind the frequencies


@pytest.mark.parametrize("p", [CENTRE, [0.1, 0.08, 0.15]])
def test_reduced_stiffness_matches_energy_curvature(p):
    """K_r must equal the curvature of M·g·z along the constraint manifold.

    rigid.py builds K_r analytically as Σ T_i ∇²l_i projected onto the free directions, relying on
    ∇²V = 0. This checks it against a second difference of the energy itself, which uses none of
    that reasoning. The mode frequencies are only as good as this agreement.
    """
    p = np.asarray(p, float)
    eq = rigid.equilibrium(p, PRM)
    l_cmd = rigid.commanded_lengths(p, PRM)
    _, K_r, _, N = rigid.reduced_stiffness(eq.pose, eq.tensions, PRM)

    def energy(s):
        moved = rigid.project_onto_lengths(rigid.perturb(eq.pose, N @ s), l_cmd, PRM)
        return PRM.moving_mass * PRM.g * moved.p[2]

    h = 1e-3
    fd = np.empty((2, 2))
    e = np.eye(2)
    for i in range(2):
        for j in range(2):
            fd[i, j] = (energy(h * (e[i] + e[j])) - energy(h * (e[i] - e[j]))
                        - energy(h * (-e[i] + e[j])) + energy(h * (-e[i] - e[j]))) / (4 * h**2)
    assert K_r == pytest.approx(0.5 * (fd + fd.T), rel=2e-3, abs=1e-6)


def test_modes_are_real_and_slow():
    # Gravity on a 30 mm centre-of-mass offset is a weak spring, so these are low frequencies.
    modes = rigid.swing_modes(rigid.equilibrium(CENTRE, PRM), PRM)
    assert modes.stable
    assert np.all(modes.freq_hz > 0.2) and np.all(modes.freq_hz < 20.0)
    assert modes.freq_hz[0] <= modes.freq_hz[1]


def test_frequencies_do_not_depend_on_the_mass_scale():
    """Scaling every mass together must leave the frequencies alone.

    Stiffness comes from cable tension, which is proportional to weight; the reduced mass is
    proportional to mass; so omega² = K/M is unchanged. (Changing only the *drops* moves the
    frequencies both ways, because the restoring moment grows as the drop while the inertia grows
    as its square — so that is not a test, it is a design trade: see Q-E3.)
    """
    from dataclasses import replace
    heavy = replace(PRM, moving_mass=3 * PRM.moving_mass, plate_mass=3 * PRM.plate_mass,
                    gripper_mass=3 * PRM.gripper_mass, payload_mass=3 * PRM.payload_mass)
    f1 = rigid.swing_modes(rigid.equilibrium(CENTRE, PRM), PRM).freq_hz
    f3 = rigid.swing_modes(rigid.equilibrium(CENTRE, heavy), heavy).freq_hz
    assert f3 == pytest.approx(f1, rel=1e-6)


def test_heavier_payload_does_not_change_the_tilt():
    """Tilt is set by geometry, not by mass: the disturbing and restoring moments both scale with
    weight. This is why ballast (Q-E5) cannot fix the Q-A3 tilt error."""
    from dataclasses import replace
    heavy = replace(PRM, moving_mass=2 * PRM.moving_mass, plate_mass=2 * PRM.plate_mass,
                    gripper_mass=2 * PRM.gripper_mass, payload_mass=2 * PRM.payload_mass)
    here = np.array([0.1, 0.08, 0.15])
    assert rigid.equilibrium(here, heavy).tilt_deg == pytest.approx(
        rigid.equilibrium(here, PRM).tilt_deg, rel=1e-6)


# ------------------------------------------------------------------- the degeneracy that bit us
def test_square_attachment_rectangle_is_near_singular():
    """A square platform inside the square pulley rectangle cannot control its own orientation.

    This is the finding behind ADR-0010, kept as a test so the geometry can never drift back
    without someone noticing.
    """
    from dataclasses import replace
    square = replace(PRM, attach_points=np.array([[-0.05, -0.05, 0.0], [0.05, -0.05, 0.0],
                                                  [0.05, 0.05, 0.0], [-0.05, 0.05, 0.0]]))
    here = np.array([0.1, 0.08, 0.15])
    assert rigid.wrench_conditioning(rigid.level_pose(here, square), square) > 1000
    assert rigid.wrench_conditioning(rigid.level_pose(here, PRM), PRM) < 100
