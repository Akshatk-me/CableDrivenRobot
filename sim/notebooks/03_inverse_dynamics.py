# %% [markdown]
# # 03 — Forces during a pick-and-place cycle (Q-B1, Q-B2, Q-B3)
#
# Model: L2 inverse dynamics (sim/cdpr/dynamics.py): point mass, rigid cables, swivel pulleys.
# The platform follows the planned trajectory exactly; this computes what that demands.
#
# The cycle (stops at every corner, trapezoidal speed profile):
#   pick point  →  lift 100 mm  →  move 300 mm sideways (R-06)  →  lower 100 mm  →  place point
# It runs along y = +150 mm, near the edge of the R-01 work area, where cables are least favourable.
# The delivery runs loaded; the return trip runs empty, in reverse.
#
# Part A: one cycle in detail.  Part B: how hard can we accelerate?

# %%
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cdpr import dynamics, trajectory  # noqa: E402
from cdpr.params import load  # noqa: E402

RESULTS = Path(__file__).resolve().parents[1] / "results"
RESULTS.mkdir(exist_ok=True)

Y, Z_LOW, Z_HIGH = 0.15, 0.10, 0.20
PICK, PLACE = np.array([-0.15, Y, Z_LOW]), np.array([0.15, Y, Z_LOW])
DELIVER = [PICK, PICK + [0, 0, Z_HIGH - Z_LOW], PLACE + [0, 0, Z_HIGH - Z_LOW], PLACE]
RETURN = DELIVER[::-1]
DWELL = 0.5           # s, gripper on/off at each end (assumed until EXP-05)
V_MAX = 0.20          # m/s
T_MIN = 0.5           # N, current D-11 value (provisional)
MARGIN = 0.7          # D-10

loaded, empty = load(), load(payload=None)
CABLE_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]   # validated categorical slots 1–4

# %% Part A — one delivery, pulleys at 300 mm, a_max = 1 m/s²
H_A, A_A = 0.30, 1.0
prm = loaded.with_pulley_height(H_A)
tr = trajectory.path(DELIVER, V_MAX, A_A, dt=0.002, dwell=DWELL)
res = dynamics.run(tr, prm)

print(f"Part A: pulleys {H_A*1000:.0f} mm, loaded {prm.moving_mass:.2f} kg, v_max {V_MAX} m/s, a_max {A_A} m/s²")
print(f"  delivery time            {tr.duration:.2f} s")
print(f"  tension range            {np.nanmin(res.tension):.2f} – {np.nanmax(res.tension):.2f} N")
print(f"  worst slack margin       {res.margin.min():.2f} N   (T_min = {T_MIN} N)")
print(f"  peak motor speed         {res.motor_rpm.max():.0f} rpm")
print(f"  peak torque / available  {np.nanmax(res.torque_ratio):.3f}   (limit {MARGIN})")
print(f"  peak step rate           {res.step_rate.max()/1000:.1f} kHz per driver (16 microsteps)")

fig, axes = plt.subplots(3, 1, figsize=(9, 8.5), sharex=True, constrained_layout=True)
t = tr.t
for i in range(4):
    axes[0].plot(t, res.tension[:, i], color=CABLE_COLORS[i], lw=2, label=f"Cable {i+1}")
    axes[2].plot(t, res.torque_ratio[:, i] * 100, color=CABLE_COLORS[i], lw=2)
axes[0].axhline(T_MIN, color="#888888", ls="--", lw=1)
axes[0].set_ylabel("Cable tension [N]")
axes[0].legend(frameon=False, ncol=4, loc="upper left", bbox_to_anchor=(0, 1.18))

axes[1].plot(t, res.margin, color="#2a78d6", lw=2)
axes[1].axhline(T_MIN, color="#888888", ls="--", lw=1)
axes[1].annotate(f"T_min = {T_MIN} N", (t[len(t) // 2], T_MIN), xytext=(0, -6), textcoords="offset points",
                 ha="center", va="top", fontsize=8.5, color="#555555")
axes[1].set_ylabel("Slack margin [N]\n(best min tension)")
axes[1].set_ylim(0, None)

axes[2].axhline(MARGIN * 100, color="#888888", ls="--", lw=1)
axes[2].annotate("D-10 limit 70%", (t[0], MARGIN * 100), xytext=(4, -12), textcoords="offset points",
                 fontsize=8.5, color="#555555")
axes[2].set_ylabel("Torque needed /\navailable [%]")
axes[2].set_ylim(0, 100)
axes[2].set_xlabel("Time [s]")

# Label the phases of the move from where the planned speed is non-zero.
speed = np.linalg.norm(tr.v, axis=1)
moving = speed > 1e-9
edges = np.flatnonzero(np.diff(moving.astype(int)))
starts, ends = edges[::2] + 1, edges[1::2]
for (s, e), name in zip(zip(starts, ends), ["lift", "move 300 mm", "lower"]):
    for ax in axes:
        ax.axvspan(t[s], t[e], color="#e5e5e5", alpha=0.35, lw=0)
    axes[2].text((t[s] + t[e]) / 2, 92, name, ha="center", va="top", fontsize=8.5, color="#555555")
for ax in axes:
    ax.grid(True, color="#eeeeee", lw=0.6)
    ax.spines[["top", "right"]].set_visible(False)
fig.suptitle(f"One delivery: pulleys at {H_A*1000:.0f} mm, {prm.moving_mass:.2f} kg moving mass, "
             f"v_max {V_MAX} m/s, a_max {A_A} m/s² (point-mass inverse dynamics)", fontsize=10)
fig.savefig(RESULTS / "03a_cycle_timeseries.png", dpi=150)

# %% Part B — sweep a_max for two pulley heights, loaded delivery and empty return
ACCELS = np.array([0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0])
cases = {}
for H in [0.30, 0.57]:
    for label, base, wps in [("loaded", loaded, DELIVER), ("empty", empty, RETURN)]:
        p = base.with_pulley_height(H)
        rows = []
        for a in ACCELS:
            r = dynamics.run(trajectory.path(wps, V_MAX, a, dt=0.005, dwell=DWELL), p)
            rows.append((r.margin.min(), np.nanmax(r.torque_ratio), r.traj.duration))
        cases[H, label] = np.array(rows)

print("\nPart B: worst slack margin over the cycle [N] vs a_max")
print(f"{'case':>22} " + " ".join(f"{a:6.2f}" for a in ACCELS))
for (H, label), rows in cases.items():
    print(f"{f'{H*1000:.0f} mm, {label}':>22} " + " ".join(f"{m:6.2f}" for m in rows[:, 0]))
print(f"\nPeak torque/available over all cases: {max(r[:, 1].max() for r in cases.values()):.3f}")


print("\nLargest swept a_max keeping every cable above T_min on BOTH the loaded and empty trips:")
for H in [0.30, 0.57]:
    for t_min in [0.2, 0.3, 0.5]:
        ok = (cases[H, "loaded"][:, 0] >= t_min) & (cases[H, "empty"][:, 0] >= t_min)
        if not ok[0]:
            print(f"  {H*1000:.0f} mm, T_min {t_min} N: not met even at the gentlest a_max (needs ballast, notebook 02)")
            continue
        i = len(ok) - 1 if ok.all() else int(np.argmin(ok)) - 1      # last OK before the first failure
        cycle = cases[H, "loaded"][i, 2] + cases[H, "empty"][i, 2]
        print(f"  {H*1000:.0f} mm, T_min {t_min} N: a_max up to {ACCELS[i]} m/s²  → deliver + return "
              f"{cycle:.1f} s (incl. {4*DWELL:.0f} s gripper dwell)")

fig, ax = plt.subplots(figsize=(8, 5), constrained_layout=True)
HCOL = {0.30: "#2a78d6", 0.57: "#eb6834"}
for (H, label), rows in cases.items():
    ls = "-" if label == "loaded" else "--"
    ax.plot(ACCELS, rows[:, 0], color=HCOL[H], ls=ls, lw=2, marker="o", ms=4,
            label=f"pulleys {H*1000:.0f} mm, {label}")
for t_min in [0.2, 0.5]:
    ax.axhline(t_min, color="#888888", lw=1, ls=":")
    ax.annotate(f"T_min {t_min} N", (ACCELS[-1], t_min), xytext=(-4, 4), textcoords="offset points",
                ha="right", fontsize=8.5, color="#555555")
ax.axhline(0, color="#444444", lw=0.8)
ax.set_xlabel("Maximum acceleration a_max [m/s²]")
ax.set_ylabel("Worst slack margin over the cycle [N]")
ax.set_title("How hard can the platform accelerate before a cable goes slack?\n"
             "Edge-of-work-area cycle; below 0 no tension set can keep all four cables taut", fontsize=10)
ax.grid(True, color="#eeeeee", lw=0.6)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(frameon=False, fontsize=9)
fig.savefig(RESULTS / "03b_accel_sweep.png", dpi=150)
print(f"\nSaved {RESULTS / '03a_cycle_timeseries.png'} and {RESULTS / '03b_accel_sweep.png'}")
