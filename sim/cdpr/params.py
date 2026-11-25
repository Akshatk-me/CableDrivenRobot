"""Load physical parameters from sim/params.yaml.

Every model function takes a `Params` object instead of reading numbers itself.
That keeps all numbers in one place (params.yaml) and makes design sweeps easy:
copy the Params, change one field, re-run.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import yaml

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "params.yaml"


@dataclass(frozen=True)
class Params:
    pulley_points: np.ndarray      # (4, 3) swivel-axis points D_i, world frame [m] (ADR-0009)
    pulley_radius: float           # wheel radius at the cable centreline [m]; 0 = point pulley
    attach_points: np.ndarray      # (4, 3) attachment points b_i, platform frame [m]
    moving_mass: float             # platform + gripper + payload [kg]
    # --- mass distribution, needed from L3 onwards (point-mass L1/L2 use moving_mass only) ---
    # The platform frame has its origin at the centre of the plate, in the plane of the attachment
    # points, z up. The plate is a thin square; the gripper and payload are point masses hanging
    # below it on the centreline.
    plate_mass: float              # bare plate [kg]
    plate_size: np.ndarray         # (2,) outer size [x, y] of the rectangular plate [m]
    gripper_mass: float            # [kg]
    gripper_drop: float            # gripper centre of mass below the attachment plane [m], positive down
    payload_mass: float            # [kg]; 0 for the empty return trip
    payload_drop: float            # payload centre of mass below the attachment plane [m], positive down
    min_tension: float             # below this a cable counts as slack [N]
    spool_radius: float            # [m]
    holding_torque: float          # motor torque at standstill [N·m]
    torque_margin: float           # usable fraction of available torque [-]
    g: float                       # [m/s²]
    rotor_inertia: float           # motor rotor inertia [kg·m²]
    torque_curve_rpm: np.ndarray   # speeds of the torque–speed curve [rpm]
    torque_curve_Nm: np.ndarray    # available torque at those speeds [N·m]

    def available_torque(self, rpm: np.ndarray) -> np.ndarray:
        """Torque the motor can give at a shaft speed [N·m]. Zero beyond the last curve point (conservative)."""
        return np.interp(np.abs(rpm), self.torque_curve_rpm, self.torque_curve_Nm, right=0.0)

    @property
    def component_masses(self) -> np.ndarray:
        """(3,) masses of [plate, gripper, payload] [kg]."""
        return np.array([self.plate_mass, self.gripper_mass, self.payload_mass])

    @property
    def component_heights(self) -> np.ndarray:
        """(3,) z of [plate, gripper, payload] centres of mass in the platform frame [m] (all <= 0)."""
        return np.array([0.0, -self.gripper_drop, -self.payload_drop])

    @property
    def com_offset(self) -> np.ndarray:
        """(3,) centre of mass of the whole moving assembly in the platform frame [m].

        On the centreline by construction, so only z is non-zero (and negative: the gripper and
        payload hang below the attachment plane). This offset is what gives gravity a restoring
        moment when the platform tilts (Q-A3, Q-C1).
        """
        m = self.component_masses
        return np.array([0.0, 0.0, float(m @ self.component_heights / m.sum())])

    @property
    def inertia_about_com(self) -> np.ndarray:
        """(3, 3) inertia tensor of the moving assembly about its centre of mass, platform axes [kg·m²].

        Thin rectangular plate of size (a, b) in the xy plane, plus the gripper and payload as point
        masses on the z axis. Every mass sits on the centreline, so the tensor is diagonal:
            Ixx = m_plate·b²/12 + Σ m_i·(z_i − z_com)²             (plate + parallel axis)
            Iyy = m_plate·a²/12 + Σ m_i·(z_i − z_com)²
            Izz = m_plate·(a² + b²)/12                             (point masses are on the z axis)
        Plate thickness is ignored (3 mm against a 70 mm side changes Ixx by ~0.2%).
        """
        a, b = self.plate_size
        m, z = self.component_masses, self.component_heights
        offset = float(m @ (z - self.com_offset[2]) ** 2)
        return np.diag([self.plate_mass * b**2 / 12 + offset,
                        self.plate_mass * a**2 / 12 + offset,
                        self.plate_mass * (a**2 + b**2) / 12])

    @property
    def attach_points_about_com(self) -> np.ndarray:
        """(4, 3) attachment points b_i measured from the centre of mass instead of the plate centre.

        L3/L4 use the centre of mass as the body origin, which makes the mass matrix block-diagonal.
        """
        return self.attach_points - self.com_offset

    @property
    def max_tension(self) -> float:
        """Largest cable tension the motor can hold within the torque margin, at standstill [N]."""
        return self.holding_torque * self.torque_margin / self.spool_radius

    def with_pulley_height(self, z: float) -> "Params":
        """Copy with all pulley swivel-axis points moved to height z [m] (ADR-0008: pulleys slide on the uprights)."""
        pts = self.pulley_points.copy()
        pts[:, 2] = z
        return replace(self, pulley_points=pts)


def load(path: str | Path = DEFAULT_PATH, payload: str | None = "mass") -> Params:
    """Read params.yaml.

    payload: "mass" (target payload, default), "mass_stretch" (stretch payload),
             or None (empty platform, e.g. the return trip after placing an object).
    """
    with open(path) as f:
        y = yaml.safe_load(f)
    v = lambda section, key: y[section][key]["value"]  # noqa: E731
    return Params(
        pulley_points=np.array(v("frame", "pulley_axis_points"), dtype=float),
        pulley_radius=v("pulley", "radius"),
        attach_points=np.array(v("platform", "attachment_points"), dtype=float),
        moving_mass=v("platform", "mass") + v("gripper", "mass") + (v("payload", payload) if payload else 0.0),
        plate_mass=v("platform", "mass"),
        plate_size=np.array(v("platform", "plate_size"), dtype=float),
        gripper_mass=v("gripper", "mass"),
        gripper_drop=v("gripper", "drop_below_platform"),
        payload_mass=(v("payload", payload) if payload else 0.0),
        payload_drop=v("payload", "drop_below_platform"),
        min_tension=v("cable", "min_tension"),
        spool_radius=v("spool", "radius"),
        holding_torque=v("motor", "holding_torque"),
        torque_margin=v("motor", "torque_margin"),
        g=v("environment", "g"),
        rotor_inertia=v("motor", "rotor_inertia"),
        torque_curve_rpm=np.array(y["motor"]["torque_speed_curve"]["speed_rpm"], dtype=float),
        torque_curve_Nm=np.array(y["motor"]["torque_speed_curve"]["torque_Nm"], dtype=float),
    )
