"""
CDPR swivel pulley + winch -- CadQuery port of cdpr_swivel_pulley.scad
Units: mm.  Run:  python3 cdpr_swivel_pulley.py
Writes one STEP + STL per part into ./cdpr_pulley_stl/ plus pulley_head_assembly.step.
Same parameters and coordinate frames as the OpenSCAD file.
"""

import math
import os

import cadquery as cq
from cadquery import Solid, Vector

GAMMA = 30  # assembly only: yoke swivel angle, deg
THETA = 40  # (cable not exported to STEP; kept for parity with the .scad)

# ---------------------------------------------------------------------
# 1. INPUTS - change these to match what you actually have
# ---------------------------------------------------------------------
cable_d = 0.5  # ASSUMED: 0.5 mm braided PE line
clr = 0.3  # extra diameter on bolt holes
press_fit = 0.10  # extra diameter on bearing pockets; tune with a test print

b608_id, b608_od, b608_w = 8, 22, 7  # 608 bearing
ext = 20  # ASSUMED 2020 extrusion upright
nema_face, nema_pitch, nema_boss = 42.3, 31, 22
shaft_d, shaft_flat = 5, 0.5  # D-shaft, flat 0.5 mm deep
m8_af, m8_nut_t = 13, 6.5  # M8 nut


# ---------------------------------------------------------------------
# Helpers: solids from primitives (p = start point, d = axis direction)
# ---------------------------------------------------------------------
def box(x0, y0, z0, dx, dy, dz):
    return cq.Workplane().add(Solid.makeBox(dx, dy, dz, Vector(x0, y0, z0)))


def cyl(r, h, p=(0, 0, 0), d=(0, 0, 1)):
    return cq.Workplane().add(Solid.makeCylinder(r, h, Vector(*p), Vector(*d)))


def place_y(wp, ymin):
    """Translate a solid so its lowest y equals ymin."""
    return wp.translate((0, ymin - wp.val().BoundingBox().ymin, 0))


def place_x(wp, xmin):
    return wp.translate((xmin - wp.val().BoundingBox().xmin, 0, 0))


# ---------------------------------------------------------------------
# 2. WHEEL  (axis = z, bearing and groove both centred on z = 0)
# ---------------------------------------------------------------------
# The bore is open at +z only: the bearing presses in from that face and bottoms
# out on a lip, so it cannot walk out the other side. The body is therefore
# `lip_t` thicker on the -z side, but the GROOVE stays centred on the bearing,
# which is what keeps the cable in the yoke's mid-plane.
wheel_w = b608_w
lip_t = 0.8  # retaining lip thickness
lip_r = 10.25  # lip bore radius: ø20.5, inside the 608 outer race (ø22)
wall = 2
r_groove = b608_od / 2 + wall  # 13   groove bottom radius
r_eff = r_groove + cable_d / 2  # 13.25 cable centreline radius -> r in the length model
r_flange = r_groove + 4  # 17
gw = cable_d + 1.0  # groove width at bottom
flare = 1.0  # groove widens toward the rim


def wheel():
    body = cyl(r_flange, wheel_w + lip_t, (0, 0, -wheel_w / 2 - lip_t))
    bore = cyl((b608_od + press_fit) / 2, wheel_w + 2, (0, 0, -wheel_w / 2))
    lip_bore = cyl(lip_r, lip_t + 1, (0, 0, -wheel_w / 2 - lip_t - 1))
    cx, hw = r_groove + gw / 2, gw / 2 + flare
    # Groove cross-section: U bottom (arc through r_groove) + flanks flaring to the rim.
    # Drawn in the XZ plane (local x = radius, local y = axial z), revolved about z.
    groove = (
        cq.Workplane("XZ")
        .moveTo(r_flange + 1, -hw)
        .lineTo(cx, -gw / 2)
        .threePointArc((r_groove, 0), (cx, gw / 2))
        .lineTo(r_flange + 1, hw)
        .close()
        .revolve(360, (0, 0, 0), (0, 1, 0))
    )
    return body.cut(bore).cut(lip_bore).cut(groove)


# ---------------------------------------------------------------------
# 3. YOKE  (swivel axis = z, crossbar top at z = 0, wheel plane = y = 0,
#           wheel centre at x = r_eff so the rim touches the swivel axis)
# ---------------------------------------------------------------------
# Mates with the AS-PRINTED bracket: y_out is unchanged (9.5), so the bracket's
# stop pins still limit the swivel to +-50 deg.
side_clr = 0.7  # running clearance between the wheel face and the arm
arm_t = 4.5
y_in = wheel_w / 2 + lip_t + side_clr  # 5.0  arm inner face
y_out = y_in + arm_t  # 9.5  UNCHANGED: sets the swivel stop angle
boss_h = y_in - wheel_w / 2  # 1.5  boss height onto the bearing inner race
cb_t = 12
zc = -cb_t - 2 - r_flange - 3  # -34  wheel centre. 3 mm lower than v1: an M8x25
#      swivel bolt reaching through the nyloc trap sticks ~2 mm out of the
#      crossbar's underside, and that tip has to miss the top of the wheel.
x_back, x_front = -10, r_eff + 10
ring_h, ring_d = 4, 11
m8_nyloc_t = 8.0  # M8 nyloc nut height (plain M8 nut is 6.5)

# Cheek plates and cable keeper pins. The cheeks reach past the flange so two
# M3 pins can close the mouth of the groove: without them a slack cable (a few
# tenths of a newton, Q-F5) walks over the flange and jams against an arm.
R_arm = 21.0  # cheek radius about the wheel centre (flange is 17)
pin_R = 19.0  # pin circle: 0.35 mm clear of the flange, cable cannot pass
pin_deg = (200.0, 10.0)  # just outside the wrap: entry side, exit side


def yoke():
    crossbar = box(x_back, -y_out, -cb_t, x_front - x_back, 2 * y_out, cb_t)
    ring = cyl(ring_d / 2, ring_h)
    # Arm side profile in XZ: a straight web down from the crossbar, ending in a
    # disc-shaped cheek concentric with the wheel.
    arm = (
        cq.Workplane("XZ")
        .moveTo(r_eff - 10, 0)
        .lineTo(r_eff + 10, 0)
        .lineTo(r_eff + 10, zc)
        .lineTo(r_eff - 10, zc)
        .close()
        .extrude(arm_t)
    )
    cheek = cq.Workplane("XZ").center(r_eff, zc).circle(R_arm).extrude(arm_t)
    arm = arm.union(cheek)
    y = crossbar.union(ring)
    y = y.union(place_y(arm, y_in)).union(place_y(arm, -y_out))
    y = y.union(cyl(5.5, boss_h, (r_eff, y_in - boss_h, zc), (0, 1, 0)))  # bosses on
    y = y.union(cyl(5.5, boss_h, (r_eff, -y_in, zc), (0, 1, 0)))  # the inner race
    y = y.cut(cyl((b608_id + clr) / 2, 100, (0, 0, -50)))  # swivel bolt
    nut = (
        cq.Workplane("XY")
        .workplane(offset=-cb_t - 0.01)
        .polygon(6, (m8_af + 0.3) / math.cos(math.radians(30)))
        .extrude(m8_nyloc_t + 0.5)
    )
    y = y.cut(nut)  # nyloc trap from below
    y = y.cut(cyl((b608_id + clr) / 2, 50, (r_eff, -25, zc), (0, 1, 0)))  # wheel axle
    for a in pin_deg:  # M3 keeper pins
        xp = r_eff + pin_R * math.cos(math.radians(a))
        zp = zc + pin_R * math.sin(math.radians(a))
        y = y.cut(cyl(1.7, 40, (xp, -20, zp), (0, 1, 0)))
    return y


# ---------------------------------------------------------------------
# 4. BRACKET  (swivel axis at origin, +x along the diagonal toward the
#              work area, underside z = 0 = top of upright)
#
#  *** AS PRINTED -- DO NOT CHANGE. Everything above and below is dimensioned
#  *** to fit this part as it already exists in PLA. ***
# ---------------------------------------------------------------------
D_off, plate_t, sleeve_wall, sleeve_dep = 40, 10, 3, 20
stop_deg, lug_R, lug_r = 50, 18, 2.5
# yoke side face (y = y_out) meets a pin at radius lug_R when
# lug_R * sin(alpha - gamma) = y_out + lug_r
lug_alpha = stop_deg + math.degrees(math.asin((y_out + lug_r) / lug_R))


def sleeve_square(h, grow, z0):
    s = ext + 2 * grow
    sq = (
        Solid.makeBox(s, s, h, Vector(-s / 2, -s / 2, z0))
        .rotate(Vector(0, 0, 0), Vector(0, 0, 1), 45)
        .translate(Vector(-D_off, 0, 0))
    )
    return cq.Workplane().add(sq)


def bracket():
    hd = (ext / 2 + sleeve_wall) * math.sqrt(2)  # half-diagonal of the sleeve square
    web = (
        cq.Workplane("XY")
        .polyline([(0, 21), (-D_off, hd), (-D_off, -hd), (0, -21)])
        .close()
        .extrude(plate_t)
    )
    b = cyl(21, plate_t).union(sleeve_square(plate_t, sleeve_wall, 0)).union(web)
    b = b.union(sleeve_square(sleeve_dep, sleeve_wall, -sleeve_dep))
    for s in (-1, 1):
        a = math.radians(s * lug_alpha)
        b = b.union(cyl(lug_r, 10.01, (lug_R * math.cos(a), lug_R * math.sin(a), -10)))
    b = b.cut(
        cyl((b608_od + press_fit) / 2, b608_w + 1, (0, 0, plate_t - b608_w))
    )  # bearing seat
    b = b.cut(cyl(8, plate_t, (0, 0, -1)))  # clears inner race + ring
    b = b.cut(sleeve_square(sleeve_dep + 1, clr / 2, -sleeve_dep - 1))  # upright pocket
    b = b.cut(cyl(2.75, plate_t + 2, (-D_off, 0, -1)))  # M5 into extrusion
    b = b.cut(cyl(4.75, 10, (-D_off, 0, plate_t - 5)))  # M5 head counterbore
    return b


def spacer():
    return cyl(ring_d / 2, 1).cut(cyl((b608_id + clr) / 2, 3, (0, 0, -1)))


# ---------------------------------------------------------------------
# 4b. FAIRLEAD  (same coordinate frame as the bracket)
# ---------------------------------------------------------------------
# Clamps to the upright some way below the bracket and holds the rising cable
# ON the swivel axis. Without it the cable arrives from wherever the drum last
# wound it, the swivel axis no longer coincides with the incoming cable, and
# swivelling changes the cable length below the wheel -- which is the one
# assumption ADR-0009 rests on.
# A 40 mm offcut of ø4/ø2 PTFE Bowden tube presses into the bore: cheap, round,
# and it will not saw through braided PE the way a printed edge does.
fl_h, ptfe_od = 14, 4.0


def fairlead():
    f = sleeve_square(fl_h, sleeve_wall, 0)
    f = f.union(box(-D_off, -6, 0, D_off + 6, 12, fl_h))  # arm out to the axis
    f = f.union(cyl(6, fl_h))  # tube boss on the axis
    f = f.cut(cyl(ptfe_od / 2 + 0.05, fl_h + 2, (0, 0, -1)))  # PTFE tube pocket
    f = f.cut(sleeve_square(fl_h + 2, clr / 2, -1))  # upright pocket
    # M5 clearance into a T-nut, normal to a slot face (the sleeve is at 45 deg)
    d = (1 / math.sqrt(2), 1 / math.sqrt(2), 0)
    f = f.cut(cyl(2.75, 22, (-D_off - 15, -15, fl_h / 2), d))
    return f


# ---------------------------------------------------------------------
# 4c. FIT GAUGE  (print this first, 10 minutes, saves reprinting six parts)
# ---------------------------------------------------------------------
# Four candidate bearing pockets. Push a 608 into each: you want the one that
# needs thumb pressure and stays put. The marker holes count 1..4 in the same
# order as `gauge_fits`, and the winning value goes into `press_fit` above.
gauge_fits = (0.0, 0.1, 0.2, 0.3)


def fit_gauge():
    g = box(-14, -15, 0, 28 * len(gauge_fits), 30, 4)
    for i, pf in enumerate(gauge_fits):
        x = 28 * i
        g = g.cut(cyl((b608_od + pf) / 2, 6, (x, 0, -1)))
        for k in range(i + 1):
            g = g.cut(cyl(1, 6, (x - 3 * i / 2 + 3 * k, -13, -1)))
    return g


# ---------------------------------------------------------------------
# 5. WINCH DRUM  (axis = z, hub at z = 0)
# ---------------------------------------------------------------------
drum_R = 10
g_r = cable_d / 2 + 0.15
pitch = cable_d + 0.5
turns = 12
groove_L = turns * pitch
drum_R_eff = drum_R - g_r + cable_d / 2  # 9.85 cable centreline radius on the drum
fl_t, fl_R = 2.5, drum_R + 4
hub_L, hub_R = 8, 9
z_g0 = hub_L + fl_t + 1


def drum():
    d = cyl(hub_R, hub_L)
    d = d.union(cyl(fl_R, fl_t, (0, 0, hub_L)))
    d = d.union(cyl(drum_R, groove_L + 2, (0, 0, hub_L + fl_t)))
    d = d.union(cyl(fl_R, fl_t, (0, 0, hub_L + fl_t + groove_L + 2)))
    # D bore: round bore with everything beyond x = r - flat left solid
    d_bore = cyl(shaft_d / 2 + 0.1, 200, (0, 0, -100)).intersect(
        box(shaft_d / 2 - shaft_flat - 20, -10, -100, 20, 20, 200)
    )
    d = d.cut(d_bore)
    # helical groove: circle swept along a helix of radius drum_R
    helix = cq.Wire.makeHelix(pitch, groove_L, drum_R)
    groove = (
        cq.Workplane("XZ")
        .center(drum_R, 0)
        .circle(g_r)
        .sweep(cq.Workplane().add(helix), isFrenet=True)
        .translate((0, 0, z_g0))
    )
    d = d.cut(groove)
    d = d.cut(
        cyl(1.6, hub_R + 1, (0, 0, hub_L / 2), (1, 0, 0))
    )  # M3 grub screw onto the flat
    d = d.cut(box(5, -2.9, -1, 2.7, 5.8, hub_L / 2 + 2.9 + 1))  # M3 nut trap
    d = d.cut(cyl(0.75, 30, (6, -15, z_g0), (0, 1, 0)))  # cable anchor hole (chord)
    return d


# ---------------------------------------------------------------------
# 6. MOTOR MOUNT  (motor on -y side of the plate, drum on +y side)
# ---------------------------------------------------------------------
mm_t = 5
axis_h = mm_t + nema_face / 2 + 1
base_w, base_back = 66, 45


def motor_mount():
    m = box(-(nema_face + 8) / 2, 0, 0, nema_face + 8, mm_t, axis_h + nema_face / 2 + 2)
    m = m.union(box(-base_w / 2, -base_back, 0, base_w, base_back + mm_t, mm_t))
    gusset = (
        cq.Workplane("YZ")
        .polyline([(0, 0), (-25, 0), (0, axis_h + 10)])
        .close()
        .extrude(4)
    )
    for s in (-1, 1):
        m = m.union(place_x(gusset, s * 24 - 2))
    m = m.cut(cyl((nema_boss + 0.5) / 2, mm_t + 2, (0, -1, axis_h), (0, 1, 0)))
    for i in (-1, 1):
        for j in (-1, 1):
            m = m.cut(
                cyl(
                    1.7,
                    mm_t + 2,
                    (i * nema_pitch / 2, -1, axis_h + j * nema_pitch / 2),
                    (0, 1, 0),
                )
            )
    for s in (-1, 1):  # M5 slots
        x = s * 29
        slot = (
            cyl(2.75, mm_t + 2, (x, -38, -1))
            .union(cyl(2.75, mm_t + 2, (x, -28, -1)))
            .union(box(x - 2.75, -38, -1, 5.5, 10, mm_t + 2))
        )
        m = m.cut(slot)
    return m


# ---------------------------------------------------------------------
# 7. ASSEMBLY (pulley head). Upright top at z = 0; wheel centre at z = -32.
# ---------------------------------------------------------------------
def assembly(parts):
    """Render of the built head, bought parts included."""
    a = cq.Assembly(name="pulley_head")
    a.add(sleeve_square(120, 0, -120), name="upright_2020", color=cq.Color("gray"))
    a.add(parts["bracket"], name="bracket", color=cq.Color("steelblue"))
    yk = cq.Location(Vector(0, 0, 0), Vector(0, 0, 1), GAMMA) * cq.Location(
        Vector(0, 0, -1)
    )
    a.add(parts["yoke"], name="yoke", loc=yk, color=cq.Color("orange"))
    wl = (
        yk
        * cq.Location(Vector(r_eff, 0, zc))
        * cq.Location(Vector(0, 0, 0), Vector(1, 0, 0), 90)
    )
    a.add(parts["wheel"], name="wheel", loc=wl, color=cq.Color("lightgray"))

    steel, brass = cq.Color("gray25"), cq.Color("goldenrod1")
    bearing = cyl(b608_od / 2, b608_w).cut(cyl(b608_id / 2, b608_w + 2, (0, 0, -1)))
    # swivel bearing: drops into the bracket from the top, flush with its face
    a.add(bearing, name="bearing_swivel", loc=cq.Location(Vector(0, 0, plate_t - b608_w)), color=steel)
    a.add(bearing, name="bearing_wheel", loc=wl, color=steel)
    # M8 x 25 swivel bolt, head on the bearing inner race, nyloc under the yoke
    bolt8 = cyl(4, 25).union(cyl(6.5, 5.3, (0, 0, -5.3))).union(cyl(6.5, m8_nyloc_t, (0, 0, 25 - m8_nyloc_t)))
    a.add(bolt8, name="bolt_swivel_M8x25", loc=cq.Location(Vector(0, 0, plate_t)) * cq.Location(Vector(0, 0, 0), Vector(1, 0, 0), 180), color=brass)
    # M8 x 30 wheel axle
    axle = cyl(4, 30).union(cyl(6.5, 5.3, (0, 0, -5.3))).union(cyl(6.5, m8_nyloc_t, (0, 0, 30 - m8_nyloc_t)))
    a.add(axle, name="bolt_axle_M8x30", loc=yk * cq.Location(Vector(r_eff, -y_out - 5.3, zc)) * cq.Location(Vector(0, 0, 0), Vector(1, 0, 0), -90), color=brass)
    # M3 x 25 keeper pins
    for i, ang in enumerate(pin_deg):
        xp = r_eff + pin_R * math.cos(math.radians(ang))
        zp = zc + pin_R * math.sin(math.radians(ang))
        pin = cyl(1.5, 25).union(cyl(3, 2, (0, 0, -2))).union(cyl(2.9, 4, (0, 0, 21)))
        a.add(pin, name=f"pin_keeper_M3x25_{i}", loc=yk * cq.Location(Vector(xp, -y_out - 2, zp)) * cq.Location(Vector(0, 0, 0), Vector(1, 0, 0), -90), color=brass)
    return a


if __name__ == "__main__":
    os.makedirs("cdpr_pulley_stl", exist_ok=True)
    builders = dict(
        wheel=wheel,
        yoke=yoke,
        bracket=bracket,
        spacer=spacer,
        fairlead=fairlead,
        fit_gauge=fit_gauge,
        drum=drum,
        motor_mount=motor_mount,
    )
    parts = {}
    for name, fn in builders.items():
        wp = fn()
        parts[name] = wp
        cq.exporters.export(wp, f"cdpr_pulley_stl/{name}.step")
        cq.exporters.export(
            wp, f"cdpr_pulley_stl/{name}.stl", tolerance=0.02, angularTolerance=0.1
        )
        s = wp.val()
        print(
            f"{name:12s} valid={s.isValid()} solids={len(wp.solids().vals())} volume={s.Volume():9.1f} mm^3"
        )
    assembly(parts).save("cdpr_pulley_stl/pulley_head_assembly.step")
    print(
        f"r_eff = {r_eff} mm  (sim pulley.radius / D-13 must match this)\n"
        f"wheel centre {-(zc - 1)} mm below the upright top, on the swivel axis,\n"
        f"  {D_off} mm from the upright centreline toward the work area  -> pulley_axis_points\n"
        f"swivel stops at +-{stop_deg} deg;  drum_R_eff = {drum_R_eff} mm"
    )
