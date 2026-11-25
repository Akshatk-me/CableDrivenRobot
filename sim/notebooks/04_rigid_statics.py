# %% [markdown]
# # 04 — How does the platform actually hang? (Q-A3, Q-C1, Q-C3; evidence for ADR-0010)
#
# Model: L3 rigid-body statics with rigid cables (`sim/cdpr/rigid.py`). The platform is a rigid
# body with mass distributed over the plate, the gripper and the payload; the cables are
# inextensible and set to the lengths the controller computes for a *level* platform.
#
# The central fact this notebook is about: **four cables cannot cancel their own moments.**
# Equilibrium needs six equations satisfied (three force, three moment) and there are only four
# tensions, so the platform rotates until gravity acting on the centre of mass — which hangs below
# the attachment plane — balances whatever moment is left over. Nothing in the controller can stop
# it; it is a property of the geometry.
#
# What that means for the requirements:
#
# - **Q-A3** asks how much the platform tilts. Answer: a lot, and it grows with distance from the
#   centre.
# - **R-05** (±5 mm at the object) is what actually matters, and the relevant number is not the
#   tilt angle but how far the tilt moves the gripped object sideways.
# - **Q-C1, Q-C3** the two motions four cables leave free are *rotations*, not sideways swing, and
#   their frequencies come out of the same model.
#
# Run as a script (`uv run python sim/notebooks/04_rigid_statics.py`, ~1 min) or cell by cell.

# %%
import sys
from dataclasses import replace
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cdpr import rigid  # noqa: E402
from cdpr.params import load  # noqa: E402

RESULTS = Path(__file__).resolve().parents[1] / "results"
RESULTS.mkdir(exist_ok=True)

prm = load()
WORK_HALF = 0.175                      # R-01: 350 x 350 mm work area
PULLEY_HEIGHTS = [0.30, 0.57]          # D-02 range (ADR-0008)
PLATFORM_Z = 0.10                      # R-02: carrying height, just clear of the surface
GRID = np.linspace(-0.20, 0.20, 11)    # a little beyond the work area, for context

print(f"Moving mass {prm.moving_mass:.3f} kg; centre of mass {abs(prm.com_offset[2])*1e3:.1f} mm "
      f"below the attachment plane")
print(f"Gravity restoring capacity  M·g·d = {prm.moving_mass*prm.g*abs(prm.com_offset[2]):.4f} N·m")
print(f"Attachment rectangle {np.ptp(prm.attach_points[:,0])*1e3:.0f} × "
      f"{np.ptp(prm.attach_points[:,1])*1e3:.0f} mm")

# %% [markdown]
# ## Why the attachment rectangle is not square (ADR-0010)
#
# `wrench_conditioning` is the ratio of the largest to the smallest singular value of ∂l/∂x. It
# says how unevenly four cables act on the platform's six degrees of freedom. A **square**
# attachment rectangle inside the square pulley rectangle is the degenerate case: the
# "tighten one diagonal pair, slacken the other" tension couple then produces no force *and* no
# moment, so the four cables span only three dimensions of wrench and the tensions needed to
# balance a moment are amplified without limit. With ideal point pulleys it is exactly singular.
#
# Breaking the symmetry fixes the conditioning — but it makes the *uncancelled* moment bigger, so
# it is not free. Both columns matter, and they pull in opposite directions.

# %%
PROBE = np.array([0.10, 0.08, 0.15])


def with_attachment(half_x, half_y, q=prm):
    b = np.array([[-half_x, -half_y, 0.0], [half_x, -half_y, 0.0],
                  [half_x, half_y, 0.0], [-half_x, half_y, 0.0]])
    return replace(q, attach_points=b,
                   plate_size=np.array([max(2 * half_x, 0.05), max(2 * half_y, 0.05)]))


CANDIDATES = [("50 × 50 (square)", 0.025, 0.025), ("100 × 100 (ADR-0002)", 0.05, 0.05),
              ("200 × 200 (square)", 0.10, 0.10), ("70 × 35 (ADR-0010, chosen)", 0.035, 0.0175),
              ("140 × 70 (2:1)", 0.070, 0.035), ("200 × 100 (2:1)", 0.10, 0.05)]

print(f"\n{'attachment rectangle [mm]':>26} {'conditioning':>13} {'tilt at probe':>14} "
      f"{'object error at probe':>22}")
for tag, hx, hy in CANDIDATES:
    q = with_attachment(hx, hy)
    cond = rigid.wrench_conditioning(rigid.level_pose(PROBE, q), q)
    eq = rigid.equilibrium(PROBE, q)
    flag = "" if eq.converged and eq.taut else "   (slack or not converged)"
    print(f"{tag:>26} {cond:13.0f} {eq.tilt_deg:12.1f}° {eq.payload_xy_error(q)*1e3:19.1f} mm{flag}")
print("  Square rectangles are near-singular — the tilt and tension numbers beside them cannot be")
print("  trusted, and most of the work area does not even converge. Among the usable (non-square)")
print("  options the error grows with size, so the choice is the SMALL non-square one: 70 × 35.")

# %% [markdown]
# ## Maps over the work area
#
# Three quantities at each commanded point, for both ends of the D-02 pulley-height range.

# %%
def sweep(q, z):
    """Tilt [deg], object horizontal error [mm] and slowest free-mode frequency [Hz] on a grid."""
    tilt = np.full((len(GRID), len(GRID)), np.nan)
    err = np.full_like(tilt, np.nan)
    freq = np.full_like(tilt, np.nan)
    for j, y in enumerate(GRID):
        for i, x in enumerate(GRID):
            try:
                eq = rigid.equilibrium(np.array([x, y, z]), q)
            except ValueError:                       # attachment inside a pulley wheel
                continue
            if not (eq.converged and eq.taut):       # a cable would have to push: not holdable
                continue
            tilt[j, i] = eq.tilt_deg
            err[j, i] = eq.payload_xy_error(q) * 1e3
            freq[j, i] = rigid.swing_modes(eq, q).freq_hz.min()
    return tilt, err, freq


maps = {H: sweep(prm.with_pulley_height(H), PLATFORM_Z) for H in PULLEY_HEIGHTS}

inside = (np.abs(GRID)[None, :] <= WORK_HALF) & (np.abs(GRID)[:, None] <= WORK_HALF)
print(f"\n{'pulley H':>9} {'worst tilt':>12} {'worst object error':>19} "
      f"{'% of work area within ±5 mm':>29} {'slowest mode':>14}")
for H, (tilt, err, freq) in maps.items():
    e = err[inside]
    ok = 100 * np.nanmean(e <= 5.0)
    print(f"{H:9.2f} {np.nanmax(tilt[inside]):10.1f}° {np.nanmax(e):16.1f} mm "
          f"{ok:27.0f}% {np.nanmin(freq[inside]):12.2f} Hz")

# %%
QUANTITIES = [("Tilt of the platform [°]", 0, "Oranges", None),
              ("Horizontal error at the object [mm]", 1, "Blues", 5.0),
              ("Slowest free mode [Hz]", 2, "Purples", None)]

fig, axes = plt.subplots(len(PULLEY_HEIGHTS), 3, figsize=(13, 8),
                         sharex=True, sharey=True, constrained_layout=True)
extent = [GRID[0] * 1000, GRID[-1] * 1000, GRID[0] * 1000, GRID[-1] * 1000]

for col, (label, idx, cmap, limit) in enumerate(QUANTITIES):
    vmax = max(np.nanmax(maps[H][idx]) for H in PULLEY_HEIGHTS)
    for row, H in enumerate(PULLEY_HEIGHTS):
        ax = axes[row, col]
        im = ax.imshow(maps[H][idx], origin="lower", extent=extent, cmap=cmap, vmin=0, vmax=vmax)
        if limit is not None:                       # the R-05 budget line
            cs = ax.contour(GRID * 1000, GRID * 1000, maps[H][idx], levels=[limit],
                            colors="#111111", linewidths=1.6)
            ax.clabel(cs, fmt={limit: f"{limit:.0f} mm"}, fontsize=8)
        w = WORK_HALF * 1000
        ax.plot([-w, w, w, -w, -w], [-w, -w, w, w, -w], color="#c0392b", lw=1.2)
        ax.grid(False)
        if row == 0:
            ax.set_title(label, fontsize=10)
        if row == len(PULLEY_HEIGHTS) - 1:
            ax.set_xlabel("x [mm]")
        if col == 0:
            ax.set_ylabel(f"Pulleys at {H*1000:.0f} mm\ny [mm]")
    fig.colorbar(im, ax=axes[:, col], shrink=0.7, location="bottom", pad=0.02)

fig.suptitle("L3: the platform cannot stay level away from the centre.  Red square = R-01 work area\n"
             "Four cables cannot cancel their own moments, so gravity on the centre-of-mass offset "
             "sets the orientation.\nBlack contour = R-05's ±5 mm budget: it is met only near the centre.",
             fontsize=11)
out = RESULTS / "04a_tilt_and_error.png"
fig.savefig(out, dpi=150)
print(f"\nSaved {out}")

# %% [markdown]
# ## What the gripper drop buys, and what it does not (Q-E3)
#
# Tempting fix: hang the payload further below the attachment plane for a bigger restoring moment.
# Two effects fight each other, because
#
#     tilt angle θ ≈ asin(leftover moment / (M·g·d))      and      object error ≈ d·sin θ
#
# so a larger drop `d` reduces the angle but puts the object on a longer lever. To leading order
# the two cancel; what is left is a second-order effect whose sign depends on the geometry. With
# the chosen 70 × 35 rectangle the lever wins outright: the angle falls from 15° to 4° while the
# object error *grows* from 3.6 mm to 15.3 mm, and the free mode slows from 3.0 Hz to 1.1 Hz,
# which also hurts D-07 settling.
#
# **So keep the payload as close to the attachment plane as the hardware allows**: it is better for
# accuracy and for settling at the same time. (With a larger attachment rectangle the same table
# has a shallow minimum part-way out instead — the trade is not universal, it is per-geometry.)
#
# The lever that really works on accuracy is the size of the attachment rectangle, because that is
# what sets the leftover moment in the first place.

# %%
DROPS = [0.055, 0.10, 0.175, 0.275]
print(f"{'payload drop [mm]':>18} {'tilt':>8} {'object error':>14} {'slowest mode':>14}")
for d in DROPS:
    q = replace(prm, gripper_drop=max(0.03, d - 0.025), payload_drop=d)
    eq = rigid.equilibrium(PROBE, q)
    f = rigid.swing_modes(eq, q).freq_hz.min()
    print(f"{d*1e3:18.0f} {eq.tilt_deg:7.1f}° {eq.payload_xy_error(q)*1e3:11.1f} mm {f:12.2f} Hz")
print("  Angle falls, but error grows and the mode slows: for this geometry, keep the drop small.")

# %% [markdown]
# ## What the two free motions are (Q-C1, Q-C3)
#
# Q-C3 hypothesised that *swinging* would dominate. The two motions four rigid cables leave free
# are not pure anything: each carries kinetic energy in translation, in tilt and in twist at once,
# and `dominant_character()` reports which holds the most (split by energy, since metres and
# radians cannot be compared directly). Pure sideways sway and bounce both change cable lengths,
# so rigid cables resist them — those need cable stretch and belong to L4. Treat these two
# frequencies as the *lowest* the real platform will have, not the complete set.

# %%
print(f"{'point':>22} {'mode 1':>18} {'mode 2':>18}")
for p in [[0.0, 0.0, 0.10], [0.10, 0.0, 0.10], [0.10, 0.08, 0.15], [0.15, 0.12, 0.10]]:
    eq = rigid.equilibrium(np.array(p, float), prm)
    m = rigid.swing_modes(eq, prm)
    kinds = m.dominant_character()
    print(f"{str(p):>22} {m.freq_hz[0]:8.2f} Hz {kinds[0]:>12} {m.freq_hz[1]:8.2f} Hz {kinds[1]:>12}")

fig, ax = plt.subplots(figsize=(7.6, 4.6), constrained_layout=True)
line = np.linspace(0.0, 0.19, 14)
# Colour carries the pulley height (the thing being compared); line style carries which mode.
COLOURS = {0.30: "#1f6fb4", 0.57: "#c0392b"}
for H in PULLEY_HEIGHTS:
    q = prm.with_pulley_height(H)
    f1, f2 = [], []
    for x in line:
        m = rigid.swing_modes(rigid.equilibrium(np.array([x, 0.0, PLATFORM_Z]), q), q)
        f1.append(m.freq_hz[0])
        f2.append(m.freq_hz[1])
    ax.plot(line * 1000, f1, "-", color=COLOURS[H], lw=2)
    ax.plot(line * 1000, f2, "--", color=COLOURS[H], lw=2)
    ax.annotate(f"pulleys {H*1e3:.0f} mm", (line[-1] * 1000, f2[-1]), xytext=(6, 0),
                textcoords="offset points", fontsize=8, color=COLOURS[H], va="center")

ax.plot([], [], "-", color="#555555", lw=2, label="slower mode")
ax.plot([], [], "--", color="#555555", lw=2, label="faster mode")
ax.axvline(WORK_HALF * 1000, color="#555555", ls=":", lw=1)
ax.annotate("edge of R-01 area", (WORK_HALF * 1000, 0.02), xycoords=("data", "axes fraction"),
            xytext=(-6, 0), textcoords="offset points", ha="right", fontsize=8, color="#555555")
ax.set_xlim(0, 230)
ax.set_xlabel("distance from the centre along x [mm]")
ax.set_ylabel("natural frequency [Hz]")
ax.set_title("The two motions four rigid cables leave free (Q-C1)\n"
             "Neither is pure: each mixes translation, tilt and twist, and the faster one is "
             "tilt-dominated", fontsize=10)
ax.legend(fontsize=8, frameon=False, loc="center left")
ax.grid(True, alpha=0.3)
out = RESULTS / "04b_mode_frequencies.png"
fig.savefig(out, dpi=150)
print(f"\nSaved {out}")
