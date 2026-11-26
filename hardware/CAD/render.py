"""
Shaded isometric renders of the CAD, for slides and docs.  Units: mm.
Run:  uv run python hardware/CAD/render.py      -> docs/presentation/figures/cad/*.png

Tessellates the CadQuery solids directly (no STL round-trip) so what is drawn is
exactly what the build scripts produce.
"""

import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.image
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "..", "..", "docs", "presentation", "figures", "cad")

# A cool, neutral palette -- reads well projected and in greyscale.
STEEL, SLATE, TEAL, BRASS, GREY = "#55657a", "#3f4650", "#6b7785", "#8a8276", "#aab1ba"


def facets(shape, tol=0.035):
    """(N,3,3) triangle array from a CadQuery shape or assembly compound."""
    verts, tris = shape.tessellate(tol)
    v = np.array([(p.x, p.y, p.z) for p in verts])
    return v[np.array(tris)]


def draw(ax, shape, color, alpha=1.0, lw=0.0):
    tri = facets(shape)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = n / np.where(ln == 0, 1, ln)
    light = np.array([0.35, -0.6, 0.72])          # fixed key light
    shade = 0.42 + 0.58 * np.clip(n @ light, 0, 1)
    base = np.array(matplotlib.colors.to_rgb(color))
    cols = np.clip(base[None, :] * shade[:, None], 0, 1)
    pc = Poly3DCollection(tri, facecolors=cols, edgecolors="none", alpha=alpha)
    pc.set_linewidth(lw)
    ax.add_collection3d(pc)
    return tri.reshape(-1, 3)


def frame(ax, pts, elev=22, azim=-58, pad=1.04):
    """Equal aspect, tight box, no axes -- the part should fill the panel."""
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    c, r = (lo + hi) / 2, (hi - lo).max() / 2 * pad
    ax.set_xlim(c[0] - r, c[0] + r)
    ax.set_ylim(c[1] - r, c[1] + r)
    ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()


def asm(assembly, skip=(), palette=(STEEL, SLATE, TEAL, BRASS, GREY)):
    """[(shape, colour)] for one flat assembly, so parts stay distinguishable."""
    out, i = [], 0
    for ch in assembly.children:
        if ch.name in skip:
            continue
        shape = ch.obj.val() if hasattr(ch.obj, "val") else ch.obj
        out.append((shape.moved(assembly.loc * ch.loc), palette[i % len(palette)]))
        i += 1
    return out


def panel(items, path, titles=None, figsize=None, elev=22, azim=-58, dpi=200):
    """Each entry is one panel: (shape, colour), or a LIST of them for a scene."""
    n = len(items)
    fig = plt.figure(figsize=figsize or (4.6 * n, 4.4))
    for i, item in enumerate(items):
        ax = fig.add_subplot(1, n, i + 1, projection="3d", computed_zorder=False)
        group = item if isinstance(item, list) else [item]
        pts = np.vstack([draw(ax, sh, col) for sh, col in group])
        frame(ax, pts, elev, azim)
    top = 1.0 if not titles else 0.88
    if titles:
        for i, t in enumerate(titles):
            fig.text((i + 0.5) / n, 0.94, t, ha="center", va="center",
                     fontsize=15, color="#2d3748")
    fig.subplots_adjust(left=0.01, right=0.99, top=top, bottom=0.0, wspace=0.02)
    # NB: no bbox_inches="tight" -- with set_axis_off() matplotlib leaves the
    # panel labels out of the tight bbox and crops them away. Save the whole
    # canvas, then trim to what was actually drawn.
    fig.savefig(path, dpi=dpi, transparent=True)
    plt.close(fig)
    trim(path)
    print("wrote", os.path.relpath(path))


def trim(path, margin=6):
    """Crop a transparent PNG to its non-empty pixels. A 3D axes reserves a
    cube, so a flat part would otherwise sit in a sea of blank canvas."""
    im = plt.imread(path)
    if im.ndim != 3 or im.shape[2] != 4:
        return
    ys, xs = np.nonzero(im[:, :, 3] > 0.02)
    if not len(xs):
        return
    y0, y1 = max(ys.min() - margin, 0), min(ys.max() + margin + 1, im.shape[0])
    x0, x1 = max(xs.min() - margin, 0), min(xs.max() + margin + 1, im.shape[1])
    matplotlib.image.imsave(path, im[y0:y1, x0:x1])


def main():
    os.makedirs(OUT, exist_ok=True)
    import pulleys as P
    import gripper as G

    o = lambda f: os.path.join(OUT, f)

    # --- pulley head -------------------------------------------------------
    parts = {n: f() for n, f in dict(
        wheel=P.wheel, yoke=P.yoke, bracket=P.bracket, spacer=P.spacer,
        fairlead=P.fairlead, fit_gauge=P.fit_gauge, drum=P.drum,
        motor_mount=P.motor_mount).items()}
    # the 120 mm extrusion stub is context only and swamps the frame -- drop it
    panel([asm(P.assembly(parts), skip=("upright_2020",))],
          o("pulley_head_assembly.png"), figsize=(6.6, 5.6),
          elev=20, azim=-66, dpi=230)
    panel([(parts["bracket"].val(), SLATE), (parts["yoke"].val(), STEEL),
           (parts["wheel"].val(), TEAL)], o("pulley_head_parts.png"),
          ["Swivel bracket", "Yoke", "Grooved wheel"])
    panel([(parts["drum"].val(), BRASS), (parts["motor_mount"].val(), SLATE)],
          o("drum_and_mount.png"), ["Winch drum (helical groove)", "NEMA 17 mount"])

    # --- gripper -----------------------------------------------------------
    gp = {n: f() for n, f in dict(
        base_jaw=lambda: G.base("jaw"), jaw_drive=lambda: G.jaw(True),
        jaw_idler=lambda: G.jaw(False), base_hook=lambda: G.base("hook"),
        gate=G.gate).items()}
    panel([asm(G.assembly(gp, "jaw"), palette=(SLATE, GREY, STEEL, TEAL)),
           asm(G.assembly(gp, "hook"), palette=(SLATE, GREY, TEAL))],
          o("gripper_assemblies.png"),
          ["Two-finger gripper (SG90)", "Hook + powered gate"],
          figsize=(10.0, 5.2), elev=20, azim=-72, dpi=230)
    panel([(gp["base_jaw"].val(), SLATE), (gp["jaw_drive"].val(), STEEL),
           (gp["jaw_idler"].val(), STEEL)], o("gripper_parts.png"),
          ["Servo base", "Drive jaw", "Idler jaw"])
    print("done")


if __name__ == "__main__":
    main()
