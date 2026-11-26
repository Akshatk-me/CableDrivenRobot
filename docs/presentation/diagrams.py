"""
Explanatory figures for the final presentation, aimed at a non-specialist
audience. Run:  uv run python docs/presentation/diagrams.py

These are drawn from the project's own planner and inverse kinematics, not
sketched by hand, so they cannot disagree with what the robot does.
"""

import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "sim"))
OUT = os.path.join(ROOT, "docs", "presentation", "figures", "diagrams")

from cdpr import params as P          # noqa: E402
from cdpr.kinematics import cable_lengths  # noqa: E402
from cdpr.trajectory import trapezoid      # noqa: E402

INK, STEEL, TEAL, SLATE, LINE = "#1A1A1A", "#23486B", "#23486B", "#444444", "#BFBFBF"
plt.rcParams.update({"font.size": 13, "axes.edgecolor": SLATE,
                     "axes.labelcolor": SLATE, "text.color": SLATE,
                     "xtick.color": SLATE, "ytick.color": SLATE})


def save(fig, name, pad=0.03):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=200, transparent=True, bbox_inches="tight", pad_inches=pad)
    plt.close(fig)
    print("wrote", os.path.relpath(path, ROOT))


# ---------------------------------------------------------------------------
# 1. What the machine is: frame, four cables, one platform
# ---------------------------------------------------------------------------
def concept(prm):
    fig = plt.figure(figsize=(7.2, 5.4))
    ax = fig.add_subplot(111, projection="3d", computed_zorder=False)
    D = prm.pulley_points
    p = np.array([0.06, -0.04, 0.26])
    P = p + prm.attach_points

    x = [-0.32, 0.32]
    for a in x:                                   # uprights
        for b in x:
            ax.plot([a, a], [b, b], [0, 0.60], color=LINE, lw=3, zorder=1)
    for z in (0.0, 0.60):                         # top and bottom rails
        ax.plot([x[0], x[1], x[1], x[0], x[0]], [x[0], x[0], x[1], x[1], x[0]],
                [z] * 5, color=LINE, lw=3, zorder=1)

    for i in range(4):                            # cables
        ax.plot(*zip(D[i], P[i]), color=STEEL, lw=2.0, zorder=5)
        ax.scatter(*D[i], s=70, color=INK, zorder=6)
        ax.text(*(D[i] + np.array([0, 0, 0.05])), f"{i+1}", color=INK,
                ha="center", fontsize=14, fontweight="bold")

    c = np.vstack([P, P[0]])                      # platform
    ax.plot(c[:, 0], c[:, 1], c[:, 2], color=TEAL, lw=3, zorder=7)
    ax.plot([p[0], p[0]], [p[1], p[1]], [p[2], p[2] - 0.055], color=TEAL, lw=3, zorder=7)
    ax.scatter(p[0], p[1], p[2] - 0.06, s=130, marker="s", color=TEAL, zorder=8)
    ax.text(p[0] + 0.09, p[1], p[2] - 0.085, "magnet\n+ object", color=TEAL,
            fontsize=13, va="center")

    for a in x:                                   # motors
        for b in x:
            ax.scatter(a, b, 0.05, s=110, marker="s", color=SLATE, zorder=6)
    # 2D axes coordinates: a 3D text placed near the edge gets clipped away
    ax.text2D(0.015, 0.10, "4 motors, all fixed\nto the frame", color=SLATE,
              fontsize=13, transform=ax.transAxes)
    ax.text2D(0.015, 0.88, "cable 1 to 4, each on\na pulley at a top corner",
              color=INK, fontsize=13, transform=ax.transAxes)

    ax.set_xlim(-0.36, 0.36); ax.set_ylim(-0.36, 0.36); ax.set_zlim(0, 0.66)
    ax.set_box_aspect((1, 1, 0.95)); ax.view_init(elev=18, azim=-62)
    ax.set_axis_off()
    save(fig, "concept.png")


# ---------------------------------------------------------------------------
# 2. How it moves: reel one cable in, let another out
# ---------------------------------------------------------------------------
def how_it_moves(prm):
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 3.6))
    D = prm.pulley_points
    base = cable_lengths(np.array([0.0, 0.0, 0.30]), prm)
    spots = [(-0.16, "Left"), (0.0, "Centre"), (0.16, "Right")]
    for ax, (dx, label) in zip(axes, spots):
        p = np.array([dx, 0.0, 0.30])
        L = cable_lengths(p, prm)
        for i in (0, 1):                          # front pair, seen from the front
            ax.plot([D[i][0], p[0]], [D[i][2], p[2]], color=STEEL, lw=2)
            ax.scatter(D[i][0], D[i][2], s=60, color=INK, zorder=4)
        ax.plot([-0.33, 0.33], [0.60, 0.60], color=LINE, lw=3)
        ax.plot([-0.33, -0.33], [0, 0.60], color=LINE, lw=3)
        ax.plot([0.33, 0.33], [0, 0.60], color=LINE, lw=3)
        ax.plot([-0.33, 0.33], [0, 0], color=LINE, lw=3)
        ax.scatter(p[0], p[2], s=200, marker="s", color=TEAL, zorder=5)
        ax.plot([p[0], p[0]], [p[2] - 0.02, 0.055], color=LINE, lw=1.4, ls=":")
        ax.scatter(p[0], 0.03, s=150, marker="s", color=SLATE, zorder=5)  # the object
        for i, side in ((0, -1), (1, 1)):
            d = (L[i] - base[i]) * 1000
            word = "reel in" if d < -0.5 else ("let out" if d > 0.5 else "hold")
            # directly above its own pulley, clear of the cables
            ax.text(D[i][0], 0.645, f"{word}\n{abs(d):.0f} mm",
                    color=(TEAL if d < -0.5 else INK), ha="center",
                    va="bottom", fontsize=13)
        ax.set_title(label, color=INK, fontsize=15)
        ax.set_xlim(-0.50, 0.50); ax.set_ylim(-0.04, 0.88)
        ax.set_aspect("equal"); ax.axis("off")
    fig.text(0.5, 0.015, "The controller works out all four cable lengths for every point "
             "on the path, then counts out motor steps to match.",
             ha="center", color=SLATE, fontsize=13)
    fig.subplots_adjust(bottom=0.1)
    save(fig, "how_it_moves.png")


# ---------------------------------------------------------------------------
# 3. Motion planning: the speed profile the controller follows
# ---------------------------------------------------------------------------
def profile():
    v_max, a_max, dist = 0.2, 1.0, 0.30
    T, f = trapezoid(dist, v_max, a_max)
    t = np.linspace(0, T, 600)
    s, sd, sdd = f(t)
    fig, ax = plt.subplots(3, 1, figsize=(7.4, 5.6), sharex=True)
    for a, y, lab, col in ((ax[0], s * 1000, "position\n(mm)", INK),
                           (ax[1], sd, "speed\n(m/s)", STEEL),
                           (ax[2], sdd, "acceleration\n(m/s$^2$)", TEAL)):
        a.plot(t, y, color=col, lw=2.6)
        a.set_ylabel(lab, fontsize=13)
        a.spines[["top", "right"]].set_visible(False)
        a.grid(alpha=0.25)
    t_a = v_max / a_max
    for a in ax:
        for x in (t_a, T - t_a):
            a.axvline(x, color=LINE, lw=1.2, ls="--")
    ax[0].text(t_a / 2, 20, "speed\nup", ha="center", color=SLATE, fontsize=12)
    ax[0].text(T / 2, 20, "cruise", ha="center", color=SLATE, fontsize=12)
    ax[0].text(T - t_a / 2, 20, "slow\ndown", ha="center", color=SLATE, fontsize=12)
    ax[2].set_xlabel("time (s)", fontsize=13)
    ax[2].annotate("acceleration steps instantly:\nthis is what makes it swing",
                   xy=(t_a, 0), xytext=(t_a + 0.35, -0.75), fontsize=12, color=TEAL,
                   arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.6))
    save(fig, "profile.png")


# ---------------------------------------------------------------------------
# 4. Inverse kinematics: what the cable length is actually made of
# ---------------------------------------------------------------------------
def ik():
    fig, ax = plt.subplots(figsize=(6.6, 5.2))
    r, c = 1.0, np.array([0.0, 0.0])
    th = np.linspace(0, 2 * np.pi, 300)
    ax.plot(c[0] + r * np.cos(th), c[1] + r * np.sin(th), color=SLATE, lw=2.4)
    ax.add_patch(plt.Circle(c, 0.09, color=SLATE))
    p = np.array([3.1, -4.3])
    d = p - c
    dist = np.hypot(*d)
    tang = np.sqrt(dist**2 - r**2)
    alpha = np.arctan2(d[1], d[0]) + np.arccos(r / dist)
    E = c + r * np.array([np.cos(alpha), np.sin(alpha)])
    arc = np.linspace(np.pi / 2, alpha, 120)
    ax.plot(c[0] + r * np.cos(arc), c[1] + r * np.sin(arc), color=TEAL, lw=5,
            solid_capstyle="round", zorder=4)
    ax.plot([c[0], c[0]], [c[1] + r, c[1] + r + 1.9], color=STEEL, lw=2.4)
    ax.plot(*zip(E, p), color=STEEL, lw=2.4)
    ax.scatter(*p, s=170, marker="s", color=TEAL, zorder=5)
    ax.text(p[0] + 0.25, p[1], "platform", color=TEAL, fontsize=14, va="center")
    ax.text(c[0] - 0.2, c[1] + 2.1, "cable from\nthe motor", color=STEEL,
            fontsize=13, ha="center")
    ax.text(1.35, 0.55, "wrapped\non the wheel", color=TEAL, fontsize=13)
    ax.text(2.35, -2.1, "straight span", color=STEEL, fontsize=13, rotation=-50)
    ax.text(-1.6, -3.4,
            "cable length  =  arc on the wheel  +  straight span\n\n"
            "Treating the pulley as a single point is wrong by\n"
            "millimetres, which is most of our error budget.",
            color=SLATE, fontsize=13)
    ax.set_xlim(-2.0, 5.0); ax.set_ylim(-5.2, 3.2)
    ax.set_aspect("equal"); ax.axis("off")
    save(fig, "ik.png")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    prm = P.load()
    concept(prm)
    how_it_moves(prm)
    profile()
    ik()
    print("done")
