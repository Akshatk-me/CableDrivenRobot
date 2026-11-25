"""
Test platform for the CDPR -- a flat plate, one print, no supports.

Geometry is fixed by ADR-0010 / D-03: the cable attachment rectangle is 70 x 35 mm,
deliberately NOT square. The four holes sit exactly on (+-35, +-17.5) in the platform
frame, which is what sim/params.yaml calls platform.attachment_points. Everything else
here is just material around those four points.

Cable numbering (sim/params.yaml): 1 at (-x, -y), then counter-clockwise seen from above.
The notch on the +x edge is the orientation mark -- the rectangle is 2:1, so fitting it
90 deg out would silently swap the long and short axes.

Run:  python3 cdpr_platform.py      -> out_v2/platform.{step,stl}
"""
import os
import cadquery as cq

AX, AY = 35.0, 17.5        # D-03: half the 70 x 35 attachment rectangle
MARGIN = 8.0               # material around each cable hole
T = 3.2                    # plate thickness
CABLE_D = 2.0              # clearance for 0.3-0.5 mm braid plus a needle
KNOT_D, KNOT_T = 6.0, 1.2  # counterbore on top: the stopper knot pulls into this
M4_AF = 7.3                # central hex: an M4 nut (7.0 AF, 3.2 thick) drops in flush
AUX_D, AUX_X = 3.4, 15.0   # spare M3 holes if the magnet has its own bolt pattern
MAG_D, MAG_T = 25.4, 0.6   # shallow locator recess underneath, if you glue instead

W, L = 2 * (AX + MARGIN), 2 * (AY + MARGIN)    # 86 x 51


def platform():
    p = cq.Workplane("XY").rect(W, L).extrude(T).edges("|Z").fillet(4)

    # orientation notch on the +x edge
    p = p.cut(cq.Workplane("XY").center(W / 2, 0).rect(6, 6).extrude(T).rotate((W / 2, 0, 0), (W / 2, 0, 1), 45))

    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * AX, sy * AY
            p = p.cut(cq.Workplane("XY").center(x, y).circle(CABLE_D / 2).extrude(T))
            p = p.cut(cq.Workplane("XY").workplane(offset=T - KNOT_T).center(x, y)
                      .circle(KNOT_D / 2).extrude(KNOT_T))

    # Centre: a hex hole right through, the same depth as an M4 nut. Drop the nut in
    # from the top (it cannot rotate, and sits flush) and thread an eye bolt up into it
    # from below. A blind pocket would need a thicker plate than this is worth.
    p = p.cut(cq.Workplane("XY").polygon(6, M4_AF / 0.8660254).extrude(T))
    for sx in (-1, 1):
        p = p.cut(cq.Workplane("XY").center(sx * AUX_X, 0).circle(AUX_D / 2).extrude(T))
    # underside recess to seat/glue a round magnet concentric with the centre
    p = p.cut(cq.Workplane("XY").circle(MAG_D / 2).extrude(MAG_T))
    return p


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "out_v2"); os.makedirs(out, exist_ok=True)
    wp = platform(); s = wp.val()
    cq.exporters.export(wp, os.path.join(out, "platform.step"))
    cq.exporters.export(wp, os.path.join(out, "platform.stl"), tolerance=0.02, angularTolerance=0.1)
    print(f"platform {W:.0f} x {L:.0f} x {T:.1f} mm   valid={s.isValid()}  volume={s.Volume():.0f} mm^3")
    print(f"  solid PLA mass ~{s.Volume() * 1.24e-3:.1f} g   (params.yaml assumes platform.mass = 80 g)")
    print(f"  cable holes at (+-{AX}, +-{AY}) = platform.attachment_points, D-03")
