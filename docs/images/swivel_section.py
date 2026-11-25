"""Cross-section through the swivel axis. Numbers come from the CAD, not from memory."""
import sys, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon
sys.path.insert(0, "/home/akshatk/Acads/Mechtype/MechatronicSystemDesign/hardware/CAD/cdpr_frame_v2")
import cdpr_swivel_pulley as P, frame_v2 as F

HT, SINK, PT = F.HOUS_T, F.SEAT_SINK, F.PLATE_T
btop, bbot = HT - SINK, HT - SINK - P.b608_w          # 9.75, 2.75  bearing faces
ydrop = SINK + 1.0                                     # yoke hangs 1 mm below the housing...
ytop = -ydrop                                          # ...so its top face is here (-1.25)
nut_b, nut_t = P.nut_z0 - ydrop, P.nut_z0 + P.m8_nut_t - ydrop
zc = P.zc - ydrop
PLA_H, PLA_Y, STEEL, BRASS, MDF = "#4169e1", "#ff9f1c", "#777777", "#c9a227", "#c8a882"

fig, ax = plt.subplots(figsize=(11, 9))
def box(x0, x1, z0, z1, c, a=1.0, ec="black", lw=0.8, hatch=None, z=2):
    ax.add_patch(Rectangle((x0, z0), x1-x0, z1-z0, fc=c, ec=ec, lw=lw, alpha=a, hatch=hatch, zorder=z))

# --- MDF plate, ø20 hole
for s in (-1, 1):
    box(s*10, s*45, HT, HT+PT, MDF, z=1)
# --- housing: boss both sides, inboard ear out to +38
for x0, x1 in ((-15, -11.05), (11.05, 38)):
    box(x0, x1, 0, HT, PLA_H, z=1)
box(-11.05, 11.05, 0, bbot, PLA_H, z=1)                 # floor under the seat...
box(-8, 8, 0, bbot, "white", ec="none", z=1)            # ...with the ø16 bore through it
for s in (-1, 1):                                       # shoulder edge highlight
    ax.plot([s*8, s*11.05], [bbot, bbot], color="red", lw=2.5, zorder=6)
# M4 ear screw
box(29.75, 34.25, 0, HT+PT, "white", ec="none", z=2)
box(30.2, 33.8, 3.5, HT+PT+3, BRASS, z=3)
box(28.3, 35.7, 0, 3.5, BRASS, z=3)                     # M4 nut in its pocket
# --- bearing
for s in (-1, 1):
    box(s*4, s*6.1, bbot, btop, STEEL, z=4)             # inner race
    box(s*8.9, s*11, bbot, btop, STEEL, z=4)            # outer race
    ax.add_patch(Circle((s*7.5, (bbot+btop)/2), 2.35, fc="#bbbbbb", ec="black", lw=0.6, zorder=4))
# --- bolt: M8 x 20 socket cap, head straight onto the inner race (NO washer)
box(-4, 4, btop-20, btop, BRASS, z=5)
box(-6.5, 6.5, btop, btop+8, BRASS, z=5)
# --- yoke
box(-5.5, 5.5, ytop, bbot, PLA_Y, z=3)                  # ring, up inside the ø16 bore
box(-10, 23.25, ytop-P.cb_t, ytop, PLA_Y, z=3)          # crossbar
box(-6.65, 6.65, nut_b, nut_t, BRASS, z=4)              # captive M8 nut in its slot
ax.add_patch(Circle((P.r_eff, zc), P.R_arm, fc=PLA_Y, ec="black", lw=0.8, zorder=2))   # cheek
ax.add_patch(Circle((P.r_eff, zc), P.r_flange, fc="#dddddd", ec="black", lw=0.8, zorder=3))
ax.add_patch(Circle((P.r_eff, zc), P.r_eff, fc="none", ec="k", lw=0.6, ls=":", zorder=4))
# cable
ax.plot([0, 0], [zc, zc-28], color="darkgreen", lw=2, zorder=5)
ax.plot([P.r_eff, 42], [zc+P.r_eff, zc+P.r_eff-16], color="darkgreen", lw=2, zorder=5)
# --- the gap, on the clear left side
ax.annotate("", xy=(-12.5, 0), xytext=(-12.5, ytop), arrowprops=dict(arrowstyle="<->", color="red", lw=1.6))

def lab(txt, xy, xytext, c="black", fs=9):
    ax.annotate(txt, xy=xy, xytext=xytext, fontsize=fs, color=c, ha="left", va="center",
                arrowprops=dict(arrowstyle="->", color=c, lw=1, shrinkB=2), zorder=10,
                bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=c, alpha=0.95))

# LEFT column: the parts that rotate with the yoke
lab("M8 x 20 socket cap head,\nstraight onto the INNER race.\nNo washer: one would cost\n1.6 mm of thread engagement",
    (-4, btop + 4), (-61, 20), "#8a6d00")
lab("optional spacer ø11 x 1\nfits HERE, between the\ninner race and the ring", (-2.5, bbot + 0.4), (-61, 9), "crimson")
lab(f"{ydrop:.2f} mm air gap:\nthe yoke never touches\nthe housing", (-12.5, ytop/2), (-61, -1), "red")
lab("yoke ring ø11, up inside the\nø16 bore, 2.5 mm clear", (-5.5, 0.4), (-61, -9), "#b35c00")
lab("M8 nut, slid in sideways,\ncaptive in the crossbar", (-6.65, (nut_b+nut_t)/2), (-61, -17), "#8a6d00")
lab("incoming cable ON the swivel axis", (0, zc-22), (-61, -48), "darkgreen")

# RIGHT column: the parts that stay still
lab("8 mm MDF plate, ø20 hole", (26, HT + PT/2), (41, 24))
lab("M4 x 18 into the ear", (32, HT + PT), (41, 17), "#8a6d00")
lab("608, seals removed", (10.5, btop - 2), (41, 10), "#444")
lab("shoulder ø16 -> ø22.1 carries the\nouter race. Cable load pushes the\nbearing DOWN onto it, so it cannot\nfall out; the plate caps it from above",
    (10, bbot), (41, 1), "red")
lab("out to the platform", (34, zc + P.r_eff - 10), (41, -14), "darkgreen")

ax.text(-61, -30, "orange = rotates with the yoke\nblue = printed housing, fixed\ngrey = steel bearing\ngold = bought fasteners",
        fontsize=8.5, va="top", bbox=dict(boxstyle="round,pad=0.4", fc="#f6f6f6", ec="#999"))
ax.plot([0, 0], [HT+PT+6, zc-30], color="k", lw=0.7, ls="-.", zorder=1)
ax.text(0.8, HT+PT+7, "swivel axis", fontsize=8, rotation=90, va="top")

ax.set_xlim(-64, 62); ax.set_ylim(zc-32, HT+PT+10); ax.set_aspect("equal")
ax.set_xlabel("mm from the swivel axis"); ax.set_ylabel("mm (housing underside = 0)")
ax.set_title("Swivel head, section through the axis — load path and clearances", fontweight="bold")
ax.grid(alpha=0.15); fig.tight_layout()
fig.savefig("/home/akshatk/Acads/Mechtype/MechatronicSystemDesign/docs/images/swivel-stack-section.png", dpi=170)
print("bearing faces z", bbot, btop, "| yoke top", ytop, "| nut", round(nut_b,2), round(nut_t,2))
print("M8x20 from the head bottom at", btop, "-> tip at", btop-20, "; nut far face at", round(nut_b,2))
