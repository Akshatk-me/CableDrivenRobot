# %% [markdown]
# # 05 — Presentation figures for L3
#
# Not a new result: this re-renders the Q-A3 / Q-E2 findings from `04_rigid_statics.py` as
# single-message figures sized for slides (large type, one idea per figure). The analysis lives in
# `docs/questions.md` and ADR-0010; this file only draws.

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

plt.rcParams.update({
    "font.size": 14, "axes.titlesize": 16, "axes.labelsize": 14,
    "xtick.labelsize": 12, "ytick.labelsize": 12, "legend.fontsize": 12,
    "figure.facecolor": "white", "savefig.facecolor": "white",
    "axes.spines.top": False, "axes.spines.right": False,
})

prm = load()
WORK_HALF = 0.175
PROBE = np.array([0.10, 0.08, 0.15])
ACCENT, WARN = "#1f6fb4", "#c0392b"


def rect(half_x, half_y):
    b = np.array([[-half_x, -half_y, 0.0], [half_x, -half_y, 0.0],
                  [half_x, half_y, 0.0], [-half_x, half_y, 0.0]])
    return replace(prm, attach_points=b,
                   plate_size=np.array([max(2 * half_x, 0.05), max(2 * half_y, 0.05)]))


# %% ------------------------------------------------------------------ Figure 1: the headline
GRID = np.linspace(-0.19, 0.19, 13)
tilt = np.full((len(GRID), len(GRID)), np.nan)
err = np.full_like(tilt, np.nan)
for j, y in enumerate(GRID):
    for i, x in enumerate(GRID):
        try:
            eq = rigid.equilibrium(np.array([x, y, 0.10]), prm)
        except ValueError:
            continue
        if eq.converged and eq.taut:
            tilt[j, i] = eq.tilt_deg
            err[j, i] = eq.payload_xy_error(prm) * 1e3

fig, axes = plt.subplots(1, 2, figsize=(13, 5.6), constrained_layout=True)
extent = [GRID[0] * 1e3, GRID[-1] * 1e3, GRID[0] * 1e3, GRID[-1] * 1e3]
for ax, data, label, cmap in [(axes[0], tilt, "Platform tilt [°]", "Oranges"),
                              (axes[1], err, "Sideways error at the object [mm]", "Blues")]:
    im = ax.imshow(data, origin="lower", extent=extent, cmap=cmap, vmin=0)
    w = WORK_HALF * 1e3
    ax.plot([-w, w, w, -w, -w], [-w, -w, w, w, -w], color="#c0392b", lw=2)
    ax.set_xlabel("x [mm]")
    ax.set_title(label)
    fig.colorbar(im, ax=ax, shrink=0.85)
axes[0].set_ylabel("y [mm]")
cs = axes[1].contour(GRID * 1e3, GRID * 1e3, err, levels=[5.0], colors="#111111", linewidths=2.5)
axes[1].clabel(cs, fmt={5.0: "R-05 limit, ±5 mm"}, fontsize=11)
fig.suptitle("Four cables cannot cancel their own moments, so the platform hangs tilted\n"
             "Red square = the 350 × 350 mm work area we promised (R-01)", fontsize=17)
fig.savefig(RESULTS / "05a_slide_tilt_error.png", dpi=160)
inside = (np.abs(GRID)[None, :] <= WORK_HALF) & (np.abs(GRID)[:, None] <= WORK_HALF)
print("INSIDE the R-01 work area:  worst tilt %.1f°   worst object error %.1f mm   "
      "within ±5 mm: %.0f%% of area" % (np.nanmax(tilt[inside]), np.nanmax(err[inside]),
                                        100 * np.nanmean(err[inside] <= 5)))

# %% ------------------------------------------------------- Figure 2: the design trade-off
CANDS = [("50 × 50", 0.025, 0.025), ("100 × 100\n(original)", 0.05, 0.05), ("200 × 200", 0.10, 0.10),
         ("70 × 35\n(chosen)", 0.035, 0.0175), ("140 × 70", 0.070, 0.035), ("200 × 100", 0.10, 0.05)]
QUARTER = np.linspace(0.0, WORK_HALF, 4)

rows = []
for tag, hx, hy in CANDS:
    q = rect(hx, hy)
    cond = rigid.wrench_conditioning(rigid.level_pose(PROBE, q), q)
    worst, ok = 0.0, 0
    for x in QUARTER:
        for y in QUARTER:
            eq = rigid.equilibrium(np.array([x, y, 0.10]), q)
            if eq.converged and eq.taut:
                ok += 1
                worst = max(worst, eq.payload_xy_error(q) * 1e3)
    solved = 100 * ok / QUARTER.size ** 2
    if solved < 99:                      # error was measured only where it converged: not comparable
        tag += f"\n({solved:.0f}% solvable)"
    rows.append((tag, cond, worst, solved, hx == hy))

fig, ax = plt.subplots(figsize=(10.5, 6.2), constrained_layout=True)
for tag, cond, worst, solved, is_square in rows:
    chosen = "chosen" in tag
    partial = solved < 99
    ax.scatter(cond, worst, s=440 if chosen else 230,
               facecolor=("none" if partial else (WARN if is_square else ACCENT)),
               edgecolor=(WARN if is_square else "#111111"),
               marker=("*" if chosen else ("s" if is_square else "o")),
               linewidth=2.0 if partial else (1.6 if chosen else 0.8), zorder=3)
    ax.annotate(tag, (cond, worst), xytext=(0, 22 if chosen else 17), textcoords="offset points",
                ha="center", fontsize=11.5, fontweight="bold" if chosen else "normal",
                color=("#8a2f2f" if partial else "#111111"))
ax.axhline(5.0, color="#111111", ls="--", lw=2)
ax.annotate("R-05 budget, ±5 mm", (2.2e3, 9), fontsize=12)
ax.set_xscale("log")
ax.set_xlabel("Conditioning  σ₁/σ₄   (high = cables cannot control the platform's orientation)")
ax.set_ylabel("Worst sideways error\nat the object [mm]")
ax.set_title("Both ends of the obvious trade are wrong — the answer is small AND non-square\n"
             "Hollow red = square platform: near-singular, most of the workspace unsolvable",
             fontsize=15)
ax.set_xlim(2e1, 2e4)
ax.set_ylim(-6, 105)
ax.grid(True, alpha=0.3)
fig.savefig(RESULTS / "05b_slide_design_tradeoff.png", dpi=160)
print()
print(f"{'rectangle':>18}{'cond':>9}{'worst err':>12}{'solved':>9}")
for tag, cond, worst, solved, _ in rows:
    print(f"{tag.replace(chr(10),' '):>18}{cond:9.0f}{worst:10.1f}mm{solved:8.0f}%")
