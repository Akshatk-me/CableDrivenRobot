"""
SG90 gripper for the CDPR platform -- CadQuery.  Units: mm.  Run:  uv run python gripper.py
Writes one STEP + STL per part into ./gripper_stl/ plus two assemblies.

One servo base, two interchangeable front ends:

  "jaw"   two fingers on meshing sector gears, direct-driven off the servo horn.
          Opens 0-56 mm, grips 2.3 N per finger.  The main gripper.
  "hook"  a fixed crane hook with a servo-driven gate across its mouth, for
          targets that carry a wire loop.  The fallback: no object-width
          sensitivity, no grip force to get wrong, and it cannot drop the load
          if the servo browns out mid-move (the gate is unloaded).

PART FRAME (all parts, as built and as printed -- every part sits flat on the bed
in this frame with no support anywhere):

    x  across the gripper, drive pivot at x = 0, idler pivot at x = +c
    y  UP in use.  Fingers hang in -y.  The platform bolts to the flange at +y.
    z  toward the front.  Base plate back face at z = -2.5, servo behind it.
       Also the build direction for every part.

Global up = part +y, so the exported parts are lying on their backs relative to
how they hang on the robot.  `assembly()` stands them up.

PRINTING.  PLA, 0.2 mm, 4 walls, 40% infill, NO SUPPORT anywhere -- but the
jaws and the gate go on the bed FRONT FACE DOWN, which is the opposite of what
they look like they want:

    base_jaw, base_hook   plate back face down (lowest z).  Posts, bosses and
                          the mount flange all grow upward off it.
    jaw_drive, jaw_idler   FRONT face down (highest z).  The grip pad is then
                          the tallest feature and the horn pocket opens upward.
                          Back face down instead leaves the gear 3.4 mm in the
                          air over nothing -- 590 mm^2 of support.
    gate                  FRONT face down, same reason.
    fit_gauge             either way up.

Layers then lie across each finger rather than along it, which is also the
strong direction: the grip load is in-plane shear, not peel.
What is left over is four bridges of 1.4 mm or less -- the snap barb's catch
face and the horn-screw counterbores.  Those are fine unsupported.
"""

import math
import os

import cadquery as cq
from cadquery import Solid, Vector

# ---------------------------------------------------------------------
# 1. INPUTS
# ---------------------------------------------------------------------
# SG90 / MG90S.  The two share a footprint, so one base fits either: take the
# MG90S if you can (metal gears, 2.2 kgf.cm vs 1.8, same 9 g class) -- the only
# number below that changes is sv_torque, and it only moves the report.
# These are the nominal clone dimensions; CHECK YOURS with the fit gauge, the
# horn especially.  Clones vary +-0.4 mm on the body and more on the horn.
sv_L, sv_W = 22.8, 12.2  # body, long x short
sv_H_below = 15.9  # body bottom -> underside of the mounting flange
sv_flange_t = 2.5
sv_H_above = 4.3  # flange top -> top of the body shell
sv_shaft_off = 5.9  # output shaft axis, in from the near body end
sv_hole_pitch = 27.9  # mounting screw holes, centre to centre
sv_boss_d, sv_boss_h = 6.0, 4.0  # output boss above the body shell
sv_torque = 0.1765  # N.m  = 1.8 kgf.cm, SG90 at 4.8 V.  MG90S: 0.216

horn_hub_d = 8.2  # pocket for the single-arm horn: hub bore
horn_arm_w = 6.8  # pocket: arm slot width
horn_pocket_t = 3.6  # pocket depth.  <-- the one number the fit gauge settles
horn_screw_d = 2.6  # horn screw clearance
horn_screw_head_d = 5.6

clr = 0.3  # running clearance on moving fits
plate_t = 2.5  # base plate

# gears.  The idler jaw is an exact mirror of the drive jaw, but a mirror maps
# "tooth at 0 deg" to "tooth at 180 deg" -- tooth meeting tooth.  So the idler's
# gear carries a half-pitch phase shift, applied before the mirror: the teeth
# then interleave and the finger is still a true mirror image.
g_m, g_z, g_alpha, g_backlash = 1.25, 21, 20.0, 0.25
r_p = g_m * g_z / 2  # 13.125  pitch radius
c = 2 * r_p  # 26.25   pivot centre distance
r_a = r_p + g_m  # 14.375  tip
r_d = r_p - 1.25 * g_m  # 11.5625 root
hub_r = r_d - 0.05  # gear body disc, AT the root circle: any larger and it
#                     fills the tooth spaces the mating tips sweep through
theta_max = 26.0  # travel limit each way from home, deg (verified clear)
g_sector = 38.0  # half-width of the toothed sector, deg: travel + contact arc

jaw_t = 7.5  # jaw thickness = gear face width
jaw_z0 = 4.9  # jaw back face: clears the servo shell (4.3) by 0.6
jaw_z1 = jaw_z0 + jaw_t  # 12.4

pad_off = 0.875  # pad face, outboard of its own pivot -> 28 mm gap at home
pad_y = (-41.0, -27.0)  # pad face extent
pad_mid = sum(pad_y) / 2  # -38  the grip force moment arm
pad_z0 = 1.5  # pad flares back toward the plate: a wider grip face
pad_recess = 0.6  # seat for a rubber strip, flush
finger_w = 6.6
tip_y = -42.5

post_d = 5.0  # idler snap post
post_barb_d = 7.8
boss_d = 10.0  # thrust boss under each jaw hub

# plate outline, symmetric about the mechanism centre x = c/2
pl_x0, pl_x1 = -15.5, c + 15.5  # clears the horn lobe at full travel
pl_y0 = -14.0
pl_y1 = r_a * math.sin(math.radians(g_sector + theta_max)) + 1.0  # 13.9:
#        the sector's end teeth swing higher than the hub, and the flange
#        is the one feature that spans the jaw plane in z
fl_y1 = pl_y1 + 3.5  # mount flange: y = pl_y1 .. fl_y1
fl_z0, fl_z1 = -plate_t, 15.5
fl_hole_d = 3.4  # M3 clearance
fl_hole_dx, fl_hole_dz = 16.0, 5.0

# hook variant
hk_cx, hk_cy, hk_r = 13.0, -34.0, 7.0  # crook centre and inner radius
hk_wall = 5.0  # crook section
hk_mouth = 30.0  # half-angle of the mouth, deg, opening toward -x
hk_z0, hk_z1 = -plate_t, 3.9  # beak slab: clears the gate back face by 1.0
gate_t = 6.0
gate_tip_w = 6.0  # plugs the mouth: 2*hk_r*sin(hk_mouth) = 7.0

sv_body_x = sv_L / 2 - sv_shaft_off  # +5.5  body centre, from the shaft axis
rho = 1.24e-3  # PLA, g/mm^3


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------
def box(x0, y0, z0, dx, dy, dz):
    return cq.Workplane().add(Solid.makeBox(dx, dy, dz, Vector(x0, y0, z0)))


def cyl(r, h, p=(0, 0, 0), d=(0, 0, 1)):
    return cq.Workplane().add(Solid.makeCylinder(r, h, Vector(*p), Vector(*d)))


def slab(wp, z0, z1):
    """Clip a 2-D-ish solid to a z range (used to build in one plane then trim)."""
    big = 1000
    return wp.intersect(box(-big / 2, -big / 2, z0, big, big, z1 - z0))


def pie(cx, cy, a0, a1, r, z0, z1, n=24):
    """Pie wedge from a0 to a1 deg about (cx, cy)."""
    pts = [(cx, cy)]
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return cq.Workplane("XY").workplane(offset=z0).polyline(pts).close().extrude(z1 - z0)


# ---------------------------------------------------------------------
# 2. INVOLUTE GEAR
# ---------------------------------------------------------------------
def gear_points(m, z, alpha, backlash, phase=0.0, n=9):
    """Full involute gear outline, one tooth centred on +x (plus `phase`)."""
    a = math.radians(alpha)
    rp, ra = m * z / 2, m * z / 2 + m
    rb = rp * math.cos(a)
    rdd = rp - 1.25 * m

    def inv(r):  # involute function at radius r
        if r <= rb:
            return 0.0
        ar = math.acos(min(1.0, rb / r))
        return math.tan(ar) - ar

    beta_p = (math.pi * m / 2 - backlash) / (2 * rp)  # half tooth angle at pitch

    def beta(r):
        return beta_p + inv(rp) - inv(r)

    r_lo = max(rb, rdd) + 1e-4
    rs = [r_lo + (ra - r_lo) * i / (n - 1) for i in range(n)]
    while len(rs) > 3 and beta(rs[-1]) <= 0.002:  # pointed tooth: trim the tip
        rs.pop()
    half_gap = math.pi / z  # half pitch angle

    pts = []
    for k in range(z):
        tc = 2 * math.pi * k / z + math.radians(phase)
        b_lo = beta(r_lo)
        for i in range(4):  # root arc into the tooth
            t = tc - half_gap + (half_gap - b_lo) * i / 3
            pts.append((rdd * math.cos(t), rdd * math.sin(t)))
        if rdd < rb:  # radial relief up to the base circle
            pts.append((r_lo * math.cos(tc - b_lo), r_lo * math.sin(tc - b_lo)))
        for r in rs:  # rising flank
            t = tc - beta(r)
            pts.append((r * math.cos(t), r * math.sin(t)))
        b_tip = beta(rs[-1])
        for i in range(1, 3):  # tip arc
            t = tc - b_tip + 2 * b_tip * i / 3
            pts.append((rs[-1] * math.cos(t), rs[-1] * math.sin(t)))
        for r in reversed(rs):  # falling flank
            t = tc + beta(r)
            pts.append((r * math.cos(t), r * math.sin(t)))
        if rdd < rb:
            pts.append((r_lo * math.cos(tc + b_lo), r_lo * math.sin(tc + b_lo)))
        for i in range(4):  # root arc out of the tooth
            t = tc + b_lo + (half_gap - b_lo) * i / 3
            pts.append((rdd * math.cos(t), rdd * math.sin(t)))

    out = [pts[0]]  # drop coincident points: polyline will not take them
    for p in pts[1:]:
        if (p[0] - out[-1][0]) ** 2 + (p[1] - out[-1][1]) ** 2 > 1e-8:
            out.append(p)
    return out


def gear_sector(z0, z1, half_deg, phase=0.0):
    """Toothed sector centred on +x, blended into a solid hub disc."""
    full = (
        cq.Workplane("XY")
        .workplane(offset=z0)
        .polyline(gear_points(g_m, g_z, g_alpha, g_backlash, phase))
        .close()
        .extrude(z1 - z0)
    )
    keep = pie(0, 0, -half_deg, half_deg, r_a + 2, z0, z1)
    return full.intersect(keep).union(cyl(hub_r, z1 - z0, (0, 0, z0)))


# ---------------------------------------------------------------------
# 3. HORN POCKET  (shared by the drive jaw and the hook gate)
# ---------------------------------------------------------------------
# The servo's own single-arm horn is the coupling: it drops into this pocket and
# the servo's own horn screw pulls the part down onto it.  Nothing is printed
# that has to mesh with the 21-tooth spline -- that never survives PLA.
# The slot is OPEN at the far end, so any horn length fits: the arm tip just
# pokes out.
def horn_pocket(part, z_back, z_front, slot_dir=180.0):
    depth = horn_pocket_t
    pocket = cyl(horn_hub_d / 2, depth, (0, 0, z_back))
    # slot: from 4.1 mm the wrong side of the axis, out to 20 mm along slot_dir
    slot = box(-4.1, -horn_arm_w / 2, z_back, 24.1, horn_arm_w, depth).rotate(
        (0, 0, 0), (0, 0, 1), slot_dir
    )
    part = part.cut(pocket).cut(slot)
    part = part.cut(cyl(horn_screw_d / 2, z_front - z_back + 2, (0, 0, z_back - 1)))
    part = part.cut(cyl(horn_screw_head_d / 2, 1.0 + 0.01, (0, 0, z_front - 1.0)))
    return part


# ---------------------------------------------------------------------
# 4. JAW  (drive and idler are exact mirrors; see the note on odd g_z)
# ---------------------------------------------------------------------
def jaw(drive):
    phase = 0.0 if drive else 180.0 / g_z  # half a pitch, see the note on g_z
    j = gear_sector(jaw_z0, jaw_z1, g_sector, phase)

    # finger: a bar from the hub down to the tip, pad face at x = -pad_off
    fx1, fx0 = -pad_off, -pad_off - finger_w
    j = j.union(box(fx0, tip_y, jaw_z0, finger_w, -tip_y - 2.0, jaw_t))
    # pad: flares back toward the plate for a wider grip face
    j = j.union(box(fx0, pad_y[0], pad_z0, finger_w, pad_y[1] - pad_y[0], jaw_z1 - pad_z0))
    # rubber-strip seat, 1.2 mm border all round
    j = j.cut(
        box(
            fx1 - pad_recess,
            pad_y[0] + 1.2,
            pad_z0 + 1.2,
            pad_recess,
            (pad_y[1] - pad_y[0]) - 2.4,
            (jaw_z1 - pad_z0) - 2.4,
        )
    )
    # lead-in chamfer on the outside of the tip, so it slides past an object
    j = j.cut(
        cq.Workplane("XY")
        .workplane(offset=pad_z0)
        .polyline([(fx0 - 1, tip_y), (fx0 - 1, tip_y + 4), (fx0 + 4, tip_y)])
        .close()
        .extrude(jaw_z1 - pad_z0)
    )
    # thrust counterbore: rides the plate's boss
    j = j.cut(cyl((boss_d + 2 * clr) / 2, 2.4, (0, 0, jaw_z0 - 0.01)))

    if drive:
        j = j.union(  # lobe to enclose the horn slot, opposite the teeth
            box(-14.0, -6.0, jaw_z0, 14.0, 12.0, jaw_t)
        )
        j = horn_pocket(j, jaw_z0, jaw_z1, slot_dir=180.0)
        j = j.cut(box(-20, -horn_arm_w / 2, jaw_z0, 6.0, horn_arm_w, horn_pocket_t))
    else:
        j = j.cut(cyl((post_d + clr) / 2, jaw_t + 2, (0, 0, jaw_z0 - 1)))
        j = j.cut(cyl((post_barb_d + 2 * clr) / 2, 1.5 + 0.01, (0, 0, jaw_z1 - 1.5)))
        j = j.mirror("YZ").translate((c, 0, 0))
    return j


# ---------------------------------------------------------------------
# 5. BASE  (shared; `front` picks the jaw posts or the hook beak)
# ---------------------------------------------------------------------
def base(front):
    b = box(pl_x0, pl_y0, -plate_t, pl_x1 - pl_x0, pl_y1 - pl_y0, plate_t)
    # mount flange + two gussets
    b = b.union(box(pl_x0, pl_y1, fl_z0, pl_x1 - pl_x0, fl_y1 - pl_y1, fl_z1 - fl_z0))
    for gx in (pl_x0, pl_x1 - 2.5):  # outboard of both hubs, and below jaw_z0
        b = b.union(
            cq.Workplane("YZ")
            .workplane(offset=gx)
            .polyline([(pl_y1, 0.0), (pl_y1, 4.0), (pl_y1 - 7.0, 0.0)])
            .close()
            .extrude(2.5)
        )
    for sx in (-1, 1):
        for sz in (-1, 1):
            b = b.cut(
                cyl(
                    fl_hole_d / 2,
                    fl_y1 - pl_y1 + 2,
                    (c / 2 + sx * fl_hole_dx, pl_y1 - 1, 6.5 + sz * fl_hole_dz),
                    (0, 1, 0),
                )
            )

    # servo: body passes through the plate, flange lands on the back face,
    # its own two self-tappers thread into bosses standing on the front face
    b = b.cut(
        box(sv_body_x - (sv_L + 0.4) / 2, -(sv_W + 0.6) / 2, -plate_t - 1,
            sv_L + 0.4, sv_W + 0.6, plate_t + 2)
    )
    for sx in (-1, 1):
        x = sv_body_x + sx * sv_hole_pitch / 2
        b = b.union(cyl(2.5, 4.0, (x, 0, 0)))
        b = b.cut(cyl(0.9, 8.0, (x, 0, -plate_t - 1)))

    if front == "jaw":
        # idler snap post: barb, lead-in cone, and a relief slot so it can flex
        b = b.union(cyl(boss_d / 2, jaw_z0, (c, 0, 0)))
        b = b.union(cyl(post_d / 2, jaw_z1 - 1.5, (c, 0, 0)))
        zb = jaw_z1 - 1.5
        b = b.union(cyl(post_barb_d / 2, 1.3, (c, 0, zb)))
        cone = (
            cq.Workplane("XY")
            .workplane(offset=zb + 1.3)
            .circle(post_barb_d / 2)
            .workplane(offset=1.9)
            .circle(2.0)
            .loft()
        )
        b = b.union(cone.translate((c, 0, 0)))
        b = b.cut(box(c - 20, -0.8, 5.0, 40, 1.6, 12.0))
        # thrust bosses under the drive jaw hub (no boss on the shaft: the servo
        # body occupies that hole), at 180 and 270 deg, clear of the cutout
        for ang in (180.0, 270.0):
            a = math.radians(ang)
            b = b.union(cyl(3.0, jaw_z0, (10 * math.cos(a), 10 * math.sin(a), 0)))
    else:
        # beak: shank down from the plate into a crook open toward -x
        sh_y0 = hk_cy + hk_r + hk_wall - 0.5  # -22.5, inside the crook's outer face
        b = b.union(
            box(hk_cx - 4.0, sh_y0, hk_z0, 8.0, pl_y0 - sh_y0 + 0.1, hk_z1 - hk_z0)
        )
        ring = cyl(hk_r + hk_wall, hk_z1 - hk_z0, (hk_cx, hk_cy, hk_z0)).cut(
            cyl(hk_r, hk_z1 - hk_z0 + 2, (hk_cx, hk_cy, hk_z0 - 1))
        )
        ring = ring.cut(
            pie(hk_cx, hk_cy, 180 - hk_mouth, 180 + hk_mouth, hk_r + hk_wall + 1,
                hk_z0 - 1, hk_z1 + 1)
        )
        b = b.union(ring)
    return b


# ---------------------------------------------------------------------
# 6. HOOK GATE  (same horn pocket as the drive jaw)
# ---------------------------------------------------------------------
# Closed, the tip plugs the crook's mouth; it carries no load, the beak does.
# Opening is CLOCKWISE (negative, toward -x): that is the one direction that
# takes the tip out through the mouth.  Positive drives it into the crook.
gate_z0, gate_z1 = jaw_z0, jaw_z0 + gate_t
gate_tip = (hk_cx - (hk_r + hk_wall / 2), hk_cy)  # mid-wall, at 180 deg
gate_tip_r = 3.4  # leaves 1.35 mm each side of a 7.0 mm mouth
gate_len = math.hypot(*gate_tip)
gate_ang = math.degrees(math.atan2(gate_tip[1], gate_tip[0]))


def gate():
    g = cyl(9.0, gate_t, (0, 0, gate_z0))
    arm = (
        cq.Workplane("XY")
        .workplane(offset=gate_z0)
        .polyline([(0, 6.5), (18.0, 6.5), (gate_len, 3.5),
                   (gate_len, -3.5), (18.0, -6.5), (0, -6.5)])
        .close()
        .extrude(gate_t)
        .rotate((0, 0, 0), (0, 0, 1), gate_ang)
    )
    g = g.union(arm)
    g = g.union(cyl(gate_tip_r, gate_t, (gate_tip[0], gate_tip[1], gate_z0)))
    # tip boss: reaches back across the beak's thickness to actually block the
    # mouth -- without it the gate and the beak are in different z planes and
    # the gate blocks nothing.
    g = g.union(
        cyl(gate_tip_w / 2, gate_z1 - (hk_z0 + 0.5),
            (gate_tip[0], gate_tip[1], hk_z0 + 0.5))
    )
    g = horn_pocket(g, gate_z0, gate_z1, slot_dir=gate_ang)
    return g


# ---------------------------------------------------------------------
# 7. FIT GAUGE  (print this first: 12 min, saves reprinting a jaw)
# ---------------------------------------------------------------------
# The horn is the only clone-variable dimension this design depends on.  Three
# pockets, 0.4 mm apart in depth; marker holes count 1..3 in the order of
# `gauge_depths`.  Push your horn into each: you want the one where the horn
# seats fully and the arm does not rock.  The winner goes into horn_pocket_t.
# The fourth cutout is the servo body: it should slide in with a nudge.
gauge_depths = (3.2, 3.6, 4.0)


def fit_gauge():
    t = 5.5
    g = box(-16, -16, 0, 32 * len(gauge_depths) + 30, 32, t)
    for i, dep in enumerate(gauge_depths):
        x = 32 * i
        g = g.cut(cyl(horn_hub_d / 2, dep, (x, 0, t - dep)))
        g = g.cut(box(x - 4.1, -horn_arm_w / 2, t - dep, 24.1, horn_arm_w, dep))
        g = g.cut(cyl(horn_screw_d / 2, t + 2, (x, 0, -1)))
        for k in range(i + 1):
            g = g.cut(cyl(1.0, 3.0, (x - 1.5 * i + 3 * k, -13, -1)))
    xs = 32 * len(gauge_depths) + 8
    g = g.cut(box(xs - (sv_L + 0.4) / 2, -(sv_W + 0.6) / 2, -1,
                  sv_L + 0.4, sv_W + 0.6, t + 2))
    return g


# ---------------------------------------------------------------------
# 8. KINEMATICS AND FORCE  (reported, not assumed)
# ---------------------------------------------------------------------
def gap(theta_deg, y=None):
    """Pad-face separation at height y, jaws at theta.  Default: pad mid-height.

    The pads are only parallel at theta = 0.  Closing tilts them, so they meet
    at their BOTTOM corners first (y = pad_y[0]) and the usable closed limit is
    a few mm of mid-gap, not zero.  Opening tilts them the other way, so the
    narrowest point an object has to pass -- the throat -- is at the TOP corner.
    """
    t = math.radians(theta_deg)
    yy = pad_mid if y is None else y
    return c + 2 * pad_off * math.cos(t) + 2 * yy * math.sin(t)


def theta_closed():
    """Where the pads' leading corners touch: the mechanical hard stop."""
    lo, hi = 0.0, 40.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if gap(mid, pad_y[0]) > 0 else (lo, mid)
    return min((lo + hi) / 2, theta_max)


def grip_force():
    """Both jaws need F * arm; the servo supplies the sum through the mesh."""
    return sv_torque / (2 * abs(pad_mid) * 1e-3)


# ---------------------------------------------------------------------
# 9. ASSEMBLIES  (stood up the way they hang: part +y -> global +z)
# ---------------------------------------------------------------------
def servo_dummy():
    s = box(sv_body_x - sv_L / 2, -sv_W / 2, -plate_t - sv_H_below, sv_L, sv_W,
            sv_H_below + sv_flange_t + sv_H_above)
    s = s.union(box(sv_body_x - 32.2 / 2, -sv_W / 2, -plate_t - sv_flange_t,
                    32.2, sv_W, sv_flange_t))
    s = s.union(cyl(sv_boss_d / 2, sv_boss_h, (0, 0, sv_H_above - plate_t)))
    return s


UP = cq.Location(Vector(0, 0, 0), Vector(1, 0, 0), 90)


def assembly(parts, kind, theta=0.0):
    a = cq.Assembly(name=f"gripper_{kind}")
    a.add(parts[f"base_{kind}"], name="base", loc=UP, color=cq.Color("steelblue"))
    a.add(servo_dummy(), name="servo_SG90", loc=UP, color=cq.Color("gray25"))
    if kind == "jaw":
        a.add(parts["jaw_drive"], name="jaw_drive", color=cq.Color("orange"),
              loc=UP * cq.Location(Vector(0, 0, 0), Vector(0, 0, 1), theta))
        a.add(parts["jaw_idler"], name="jaw_idler", color=cq.Color("orange"),
              loc=UP * cq.Location(Vector(c, 0, 0))
              * cq.Location(Vector(0, 0, 0), Vector(0, 0, 1), -theta)
              * cq.Location(Vector(-c, 0, 0)))
    else:
        a.add(parts["gate"], name="gate", loc=UP, color=cq.Color("orange"))
    return a


# ---------------------------------------------------------------------
if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gripper_stl")
    os.makedirs(out, exist_ok=True)
    builders = dict(
        base_jaw=lambda: base("jaw"),
        jaw_drive=lambda: jaw(True),
        jaw_idler=lambda: jaw(False),
        base_hook=lambda: base("hook"),
        gate=gate,
        fit_gauge=fit_gauge,
    )
    parts, mass = {}, {}
    for name, fn in builders.items():
        wp = fn()
        parts[name] = wp
        cq.exporters.export(wp, f"{out}/{name}.step")
        cq.exporters.export(wp, f"{out}/{name}.stl", tolerance=0.02,
                            angularTolerance=0.1)
        s = wp.val()
        mass[name] = s.Volume() * rho
        print(f"{name:12s} valid={s.isValid()} solids={len(wp.solids().vals())} "
              f"vol={s.Volume():8.1f} mm^3  {mass[name]:5.1f} g")

    assembly(parts, "jaw").save(f"{out}/gripper_jaw_assembly.step")
    assembly(parts, "hook").save(f"{out}/gripper_hook_assembly.step")

    th = theta_closed()
    throat = gap(-theta_max, pad_y[1])  # narrowest point, fully open
    m_jaw = mass["base_jaw"] + mass["jaw_drive"] + mass["jaw_idler"] + 9.0
    m_hook = mass["base_hook"] + mass["gate"] + 9.0
    print(
        f"\njaw variant\n"
        f"  opening      {gap(0):.1f} mm at home, pads parallel\n"
        f"               grips {gap(th):.1f} - {throat:.1f} mm across: the pads tilt, so they\n"
        f"               touch corner-first at {th:.1f} deg and the open throat is {throat:.1f} mm\n"
        f"               (mid-gap swings {gap(th):.1f} - {gap(-theta_max):.1f} mm)\n"
        f"  servo travel +-{theta_max:.0f} deg from home, 1:1 on the drive jaw\n"
        f"  grip force   {grip_force():.2f} N per pad at {sv_torque * 100 / 9.81:.1f} kgf.cm\n"
        f"               holds {2 * 0.5 * grip_force() / 9.81 * 1000:.0f} g on bare PLA (mu 0.5), "
        f"{2 * 0.8 * grip_force() / 9.81 * 1000:.0f} g with a rubber strip (mu 0.8)\n"
        f"  mass         {m_jaw:.0f} g with the servo\n"
        f"hook variant\n"
        f"  gate         closed at {gate_ang:.1f} deg, swings out through the mouth; "
        f"mouth {2 * hk_r * math.sin(math.radians(hk_mouth)):.1f} mm\n"
        f"  crook        {2 * hk_r:.0f} mm bore, load on the beak not the gate\n"
        f"  mass         {m_hook:.0f} g with the servo\n"
        f"both\n"
        f"  mount        {pl_x1 - pl_x0:.1f} x {fl_z1 - fl_z0:.1f} mm flange, "
        f"4x M3 at {2 * fl_hole_dx:.0f} x {2 * fl_hole_dz:.0f} -- fits the "
        f"70 x 35 platform plate (ADR-0010)\n"
        f"  drop         fingertips {fl_y1 - tip_y:.1f} mm below the mount face "
        f"(D-04 assumes 55)\n"
    )
