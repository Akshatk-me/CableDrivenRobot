"""L3 — 6-DOF statics of the rigid platform, with rigid (inextensible) cables.

Questions it answers (Q-A3, Q-C1, Q-C3, and the D-09 tilt limit): when the controller commands a
level platform at a point, which way does the platform actually hang, what tension does each cable
carry, and how fast does it swing?

Why rigid cables
----------------
The controller has four cables and the platform has six degrees of freedom, so four commanded
lengths cannot fix the pose: two degrees of freedom are left over, and gravity decides them.
Treating the cables as inextensible makes this an exact, parameter-free statement — the answer does
not depend on the cable stiffness EA, which is still unmeasured (Q-F1). Real cables stretch about
0.5 mm at these tensions, so this is the stiff limit that L4 must reproduce when EA is large.

The model
---------
Body origin: the **centre of mass**, which makes the mass matrix block-diagonal. The commanded
position `p_cmd` is still the plate centre (as in L1/L2), and `Pose.plate_origin` converts back.

Pose x = (p, R).  Potential energy  V = M·g·p_z.  Commanded lengths  l_cmd = IK(p_cmd, R = I).

Equilibrium is a constrained stationary point: minimise V subject to l_i(x) = l_cmd_i. Introducing
one multiplier per cable (which turns out to be its tension T_i) gives

    l(x) − l_cmd = 0                                    4 equations   (cables are taut and rigid)
    J(x)ᵀ T + ∇V = 0                                    6 equations   (force and moment balance)

where J = ∂l/∂x. The second line is exactly Σ T_i·[u_i ; r_i × u_i] = [0,0,M·g ; 0]: lengthening a
cable by δl under tension T does work −T·δl on the platform, so the generalised cable force is
−Jᵀ T. `wrench_matrix` builds the same thing geometrically, and `test_rigid.py` checks the two agree.

Ten equations in ten unknowns (x, T), solved by least squares from the level pose.

Small oscillations (Q-C1, Q-C3)
-------------------------------
Perturb about equilibrium in the chart below. The four rigid cables hold four directions fixed, so
only the two leftover degrees of freedom can move: these are the **swing** modes. Let N (6×2) span
null(J). Reducing the mass matrix and the Hessian of the Lagrangian onto it gives

    M_r = Nᵀ M₆ N,     K_r = Nᵀ (∇²V + Σ T_i ∇²l_i) N = Nᵀ (Σ T_i ∇²l_i) N

because V is linear in x, so ∇²V = 0: **all** the stiffness is cable tension times the curvature of
the length functions, exactly as a pendulum's stiffness is its tension times 1/L.

Bounce and twist need the cables to stretch, so they are not in this model; they come with L4.

Chart for perturbations
-----------------------
A pose is stored as (p, R); a 6-vector x perturbs a reference pose (p₀, R₀) as

    p = p₀ + x[0:3],      R = exp([x[3:6]]×) · R₀

so x[0:3] is a world-frame displacement of the centre of mass and x[3:6] a world-frame rotation
vector. At x = 0 the derivative with respect to x[3:6] is the world angular velocity, which is what
makes M₆ = diag(M·I₃, R·I_body·Rᵀ) correct.

Assumptions on top of the ones in docs/simulation-plan.md
---------------------------------------------------------
- Cables inextensible and taut; a solution with a negative tension is reported, not hidden, and
  means the platform cannot hang that way with cables that only pull.
- Swivel-pulley geometry exactly as L0 (ADR-0009), evaluated at the tilted pose.
- Plate is a thin square; gripper and payload are point masses on the centreline (see params.py).
- The platform is commanded level (orientation control is out of scope, requirements v2).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.spatial.transform import Rotation

from . import kinematics
from .params import Params

EZ = np.array([0.0, 0.0, 1.0])
_H_JAC = 1e-6      # step for the first derivatives of cable length
_H_HESS = 1e-4     # step for the second derivatives (needs to be larger: differences of differences)


# --------------------------------------------------------------------------------------- poses


@dataclass
class Pose:
    """Platform pose: centre-of-mass position in the world, and body-to-world rotation."""

    p: np.ndarray      # (3,) centre of mass, world frame [m]
    R: np.ndarray      # (3, 3) body -> world

    def plate_origin(self, prm: Params) -> np.ndarray:
        """Position of the plate centre (the point L1/L2 call `p`) [m]."""
        return self.p - self.R @ prm.com_offset

    def body_point(self, prm: Params, drop: float) -> np.ndarray:
        """World position of a point on the platform centreline, `drop` metres below the plate [m]."""
        return self.p + self.R @ (np.array([0.0, 0.0, -drop]) - prm.com_offset)

    @property
    def tilt_deg(self) -> float:
        """Angle between the platform normal and vertical [deg]. This is the tilt D-09 limits."""
        return float(np.degrees(np.arccos(np.clip(self.R[:, 2] @ EZ, -1.0, 1.0))))

    @property
    def twist_deg(self) -> float:
        """Rotation about the platform normal, with the tilt removed [deg].

        Split R = R_twist(about body z) after the shortest rotation that tips world z onto body z,
        so tilt and twist are separated exactly rather than only for small angles.
        """
        n = self.R[:, 2]
        axis = np.cross(EZ, n)
        s = np.linalg.norm(axis)
        if s < 1e-12:
            r_tilt = np.eye(3)
        else:
            ang = np.arctan2(s, np.clip(EZ @ n, -1.0, 1.0))
            r_tilt = Rotation.from_rotvec(axis / s * ang).as_matrix()
        return float(np.degrees(Rotation.from_matrix(r_tilt.T @ self.R).as_rotvec()[2]))


def perturb(ref: Pose, x: np.ndarray) -> Pose:
    """Apply the 6-vector chart described in the module docstring to a reference pose."""
    return Pose(ref.p + x[:3], Rotation.from_rotvec(x[3:6]).as_matrix() @ ref.R)


def level_pose(p_cmd: np.ndarray, prm: Params) -> Pose:
    """The pose the controller is asking for: plate centre at p_cmd, platform level."""
    return Pose(np.asarray(p_cmd, dtype=float) + prm.com_offset, np.eye(3))


# ------------------------------------------------------------------------ cable geometry at a pose


def _about_com(prm: Params) -> Params:
    """Params whose attachment points are measured from the centre of mass, for use with L0."""
    return replace(prm, attach_points=prm.attach_points_about_com)


def cable_lengths(pose: Pose, prm: Params) -> np.ndarray:
    """(4,) cable lengths at a pose [m]. Same L0 swivel-pulley model, evaluated off-level."""
    return kinematics.cable_lengths(pose.p, _about_com(prm), pose.R)


def commanded_lengths(p_cmd: np.ndarray, prm: Params) -> np.ndarray:
    """(4,) lengths the controller sends for a level platform with its plate centre at p_cmd [m]."""
    return kinematics.cable_lengths(np.asarray(p_cmd, dtype=float), prm)


def wrench_matrix(pose: Pose, prm: Params) -> np.ndarray:
    """(6, 4) matrix A with A @ T = the force and moment the cables apply, about the centre of mass.

    Column i is [u_i ; r_i × u_i]: the unit pull direction, and its moment arm from the centre of
    mass to the attachment point.
    """
    pc = _about_com(prm)
    g = kinematics.geometry(pose.p, pc, pose.R)
    u = (g.exit - g.attach)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    r = g.attach - pose.p
    return np.vstack([u.T, np.cross(r, u).T])


def gravity_wrench(prm: Params) -> np.ndarray:
    """(6,) wrench the cables must supply: weight up, no moment (gravity acts at the centre of mass)."""
    return np.array([0.0, 0.0, prm.moving_mass * prm.g, 0.0, 0.0, 0.0])


def length_jacobian(ref: Pose, prm: Params, x: np.ndarray | None = None) -> np.ndarray:
    """(4, 6) J = dl/dx about `ref`, by central differences."""
    x = np.zeros(6) if x is None else x
    J = np.empty((4, 6))
    for k in range(6):
        step = np.zeros(6)
        step[k] = _H_JAC
        J[:, k] = (cable_lengths(perturb(ref, x + step), prm)
                   - cable_lengths(perturb(ref, x - step), prm)) / (2 * _H_JAC)
    return J


def length_hessians(ref: Pose, prm: Params) -> np.ndarray:
    """(4, 6, 6) second derivatives d²l_i/dx² about `ref`, by central differences.

    This curvature is the entire source of swing stiffness (see the module docstring).
    """
    h = _H_HESS
    l0 = cable_lengths(ref, prm)
    H = np.empty((4, 6, 6))
    e = np.eye(6)
    diag = np.empty((6, 4))
    plus = np.empty((6, 4))
    minus = np.empty((6, 4))
    for k in range(6):
        plus[k] = cable_lengths(perturb(ref, h * e[k]), prm)
        minus[k] = cable_lengths(perturb(ref, -h * e[k]), prm)
        diag[k] = (plus[k] - 2 * l0 + minus[k]) / h**2
    for k in range(6):
        H[:, k, k] = diag[k]
        for m in range(k + 1, 6):
            pp = cable_lengths(perturb(ref, h * (e[k] + e[m])), prm)
            mm = cable_lengths(perturb(ref, -h * (e[k] + e[m])), prm)
            # mixed second difference, reusing the one-sided values above
            val = (pp + mm - plus[k] - minus[k] - plus[m] - minus[m] + 2 * l0) / (2 * h**2)
            H[:, k, m] = H[:, m, k] = val
    return H


def mass_matrix(pose: Pose, prm: Params) -> np.ndarray:
    """(6, 6) M₆ = diag(M·I₃, R·I_body·Rᵀ) for the chart in the module docstring [SI]."""
    M6 = np.zeros((6, 6))
    M6[:3, :3] = prm.moving_mass * np.eye(3)
    M6[3:, 3:] = pose.R @ prm.inertia_about_com @ pose.R.T
    return M6


# --------------------------------------------------------------------- conditioning of the geometry


MOMENT_ARM = 0.05       # length used to put moment rows on the same footing as force rows [m]


def wrench_conditioning(pose: Pose, prm: Params) -> float:
    """Ratio of the largest to the smallest singular value of J = ∂l/∂x (dimensionless).

    **Read this before trusting any tension from this module.** The four cables act on a six
    dimensional space of platform motions, and this number says how unevenly. A large value means
    some combination of tensions produces almost no wrench, so the tensions needed to balance a
    moment are amplified by roughly this factor — and real cable stretch, not the commanded lengths,
    decides what actually happens in that direction.

    A square attachment rectangle inside the square pulley rectangle is the bad case: the
    (+,−,+,−) diagonal tension couple then produces no force and no moment at all, and this number
    goes to infinity (ADR-0010). Breaking the symmetry — a 2:1 rectangle — brings it to ~20.
    """
    sv = np.linalg.svd(length_jacobian(pose, prm), compute_uv=False)
    return float(sv[0] / sv[-1])


def tensions_at(pose: Pose, prm: Params) -> tuple[np.ndarray, float]:
    """(T, residual): the cable tensions that balance gravity at `pose`, and how well they do it.

    Solves A @ T = W in a least-squares sense, with the moment rows scaled by 1/MOMENT_ARM so that
    forces and moments carry comparable weight. At a true equilibrium the system is consistent and
    the residual is ~0; a residual well above zero means `pose` is not an equilibrium.
    """
    scale = np.array([1.0, 1.0, 1.0, 1 / MOMENT_ARM, 1 / MOMENT_ARM, 1 / MOMENT_ARM])
    A = wrench_matrix(pose, prm) * scale[:, None]
    b = gravity_wrench(prm) * scale
    T, *_ = np.linalg.lstsq(A, b, rcond=None)
    return T, float(np.max(np.abs(A @ T - b)))


def project_onto_lengths(pose: Pose, l_cmd: np.ndarray, prm: Params,
                         tol: float = 1e-15, max_iter: int = 50) -> Pose:
    """Nearest pose (least-norm Newton) with cable lengths exactly l_cmd. Does not move the free DOF."""
    x = np.zeros(6)
    for _ in range(max_iter):
        res = cable_lengths(perturb(pose, x), prm) - l_cmd
        if np.max(np.abs(res)) < tol:
            break
        J = length_jacobian(pose, prm, x)
        x = x - J.T @ np.linalg.lstsq(J @ J.T, res, rcond=None)[0]
    return perturb(pose, x)


# ------------------------------------------------------------------------------------ equilibrium


@dataclass
class Equilibrium:
    pose: Pose
    tensions: np.ndarray        # (4,) [N]
    length_residual: float      # max |l_i − l_cmd_i| [m]
    wrench_residual: float      # max scaled |A@T − W| [N]
    conditioning: float         # wrench_conditioning at the solution
    stable: bool                # the reduced Hessian is positive definite: a real minimum
    converged: bool
    commanded: np.ndarray       # (3,) commanded plate-centre position [m]

    @property
    def taut(self) -> bool:
        """True if every cable pulls. A negative tension means this pose needs a cable to push."""
        return bool(np.all(self.tensions > 0.0))

    @property
    def trustworthy(self) -> bool:
        """Converged, a genuine minimum, every cable pulling, and the geometry not near-singular."""
        return self.converged and self.stable and self.taut and self.conditioning < 200.0

    @property
    def min_tension(self) -> float:
        return float(self.tensions.min())

    @property
    def max_tension(self) -> float:
        return float(self.tensions.max())

    @property
    def tilt_deg(self) -> float:
        return self.pose.tilt_deg

    @property
    def twist_deg(self) -> float:
        return self.pose.twist_deg

    def plate_offset(self, prm: Params) -> np.ndarray:
        """(3,) how far the plate centre ended up from where it was commanded [m]."""
        return self.pose.plate_origin(prm) - self.commanded

    def payload_xy_error(self, prm: Params) -> float:
        """Horizontal distance from where the payload hangs to where it was asked to hang [m].

        The number the R-05 error budget needs: tilt times the drop below the attachment plane
        moves the gripped object sideways even when the plate centre is on target (D-09, D-04).
        """
        want = self.commanded + np.array([0.0, 0.0, -prm.payload_drop])
        return float(np.linalg.norm((self.pose.body_point(prm, prm.payload_drop) - want)[:2]))


def equilibrium(p_cmd, prm: Params, gtol: float = 1e-11, max_iter: int = 40) -> Equilibrium:
    """Solve L3: how the platform actually hangs when commanded level with its plate centre at p_cmd.

    Minimises the potential energy M·g·p_z subject to the four cable lengths equalling the commanded
    ones. Minimising (rather than solving the stationarity equations) matters: symmetric poses are
    often stationary without being stable, and a root-find happily returns those.

    Four cable lengths leave two degrees of freedom, so this is a 2-D problem. Newton on those two,
    re-projecting onto the length constraints after every step:

        reduced gradient  g_r = Nᵀ ∇V            (N spans the free motions)
        reduced Hessian   K_r = Nᵀ (Σ T_i ∇²l_i) N
        step              s   = −K_r⁻¹ g_r
    """
    p_cmd = np.asarray(p_cmd, dtype=float)
    l_cmd = commanded_lengths(p_cmd, prm)
    grad_V = np.array([0.0, 0.0, prm.moving_mass * prm.g, 0.0, 0.0, 0.0])
    pose = project_onto_lengths(level_pose(p_cmd, prm), l_cmd, prm)

    T = np.full(4, prm.moving_mass * prm.g / 4)
    stable = True
    for _ in range(max_iter):
        J = length_jacobian(pose, prm)
        N = null_basis(J)
        g_r = N.T @ grad_V
        T, _ = tensions_at(pose, prm)
        K_r = N.T @ np.einsum("i,ikm->km", T, length_hessians(pose, prm)) @ N
        K_r = 0.5 * (K_r + K_r.T)
        eig = np.linalg.eigvalsh(K_r)
        stable = bool(np.all(eig > 0))
        if np.max(np.abs(g_r)) < gtol:
            break
        # Newton where the energy curves upward; steepest descent (scaled) where it does not.
        step = -np.linalg.solve(K_r, g_r) if stable else -g_r / max(np.max(np.abs(eig)), 1e-12)
        if (norm := np.linalg.norm(step)) > 0.05:          # trust region, in reduced coordinates
            step *= 0.05 / norm
        pose = project_onto_lengths(perturb(pose, N @ step), l_cmd, prm)

    T, wres = tensions_at(pose, prm)
    lres = float(np.max(np.abs(cable_lengths(pose, prm) - l_cmd)))
    g_r = null_basis(length_jacobian(pose, prm)).T @ grad_V
    return Equilibrium(pose, T, lres, wres, wrench_conditioning(pose, prm), stable,
                       converged=lres < 1e-9 and float(np.max(np.abs(g_r))) < 1e-7,
                       commanded=p_cmd)


# --------------------------------------------------------------------------------- swing modes


def null_basis(J: np.ndarray) -> np.ndarray:
    """(6, 2) orthonormal basis of the motions that four rigid cables leave free."""
    _, _, Vt = np.linalg.svd(J)
    return Vt[J.shape[0]:].T


def reduced_stiffness(pose: Pose, T: np.ndarray, prm: Params):
    """(eigenvalues, K_r, M_r, N) of the 2-DOF system left free by four rigid cables.

    The Lagrangian Hessian is ∇²V + Σ T_i ∇²l_i, and V = M·g·p_z is **linear** in the chart, so
    ∇²V = 0 and every bit of stiffness is cable tension times the curvature of a length function —
    the same mechanism that makes a pendulum's stiffness its tension over its length.
    """
    J = length_jacobian(pose, prm)
    N = null_basis(J)
    K = np.einsum("i,ikm->km", T, length_hessians(pose, prm))
    K_r = N.T @ K @ N
    M_r = N.T @ mass_matrix(pose, prm) @ N
    K_r, M_r = 0.5 * (K_r + K_r.T), 0.5 * (M_r + M_r.T)
    w2 = np.linalg.eigvals(np.linalg.solve(M_r, K_r))
    return np.sort(np.real(w2)), K_r, M_r, N


@dataclass
class SwingModes:
    freq_hz: np.ndarray        # (2,) natural frequencies of the two free degrees of freedom
    shapes: np.ndarray         # (6, 2) mode shapes: rows 0-2 translation [m], 3-5 rotation [rad]
    stable: bool               # both eigenvalues positive: the equilibrium is a minimum
    conditioning: float        # carried through, because a near-singular geometry voids these numbers
    energy_split: np.ndarray   # (n_modes, 3) fraction of kinetic energy in translation / tilt / twist

    @property
    def period_s(self) -> np.ndarray:
        return 1.0 / self.freq_hz

    def dominant_character(self) -> list[str]:
        """For each mode, where most of its kinetic energy sits — the Q-C3 question.

        Split by energy rather than by raw vector components: translations are in metres and
        rotations in radians, so comparing their magnitudes directly needs an arbitrary length
        scale. Energy needs none.
        """
        return [["translation", "tilt", "twist"][int(np.argmax(row))] for row in self.energy_split]


def swing_modes(eq: Equilibrium, prm: Params) -> SwingModes:
    """Natural frequencies of the two unconstrained motions (Q-C1, Q-C3).

    Cables are rigid here, so bounce (cable stretch) and the sway modes it allows are absent by
    construction: they need L4. What is left are the motions four lengths cannot pin down.
    """
    w2, K_r, M_r, N = reduced_stiffness(eq.pose, eq.tensions, prm)
    vals, vec = np.linalg.eig(np.linalg.solve(M_r, K_r))
    shapes = N @ np.real(vec)[:, np.argsort(np.real(vals))]

    # Kinetic energy of each mode, split into translation, tilt (about horizontal axes) and twist.
    i_world = np.diag(eq.pose.R @ prm.inertia_about_com @ eq.pose.R.T)
    split = np.empty((shapes.shape[1], 3))
    for k in range(shapes.shape[1]):
        v = shapes[:, k]
        e = np.array([prm.moving_mass * float(v[:3] @ v[:3]),
                      float(i_world[:2] @ v[3:5] ** 2),
                      float(i_world[2] * v[5] ** 2)])
        split[k] = e / e.sum()
    return SwingModes(np.sqrt(np.abs(w2)) / (2 * np.pi), shapes, bool(np.all(w2 > 0)),
                      eq.conditioning, split)
