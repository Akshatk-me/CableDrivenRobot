"""
CDPR frame v2 -- posts held in printed feet at both ends, pulleys hang from the top plate.
Run:  python3 frame_v2.py      (needs cdpr_swivel_pulley.py next to it or one folder up)

World frame: z = 0 is the base top (the work surface). Corner 1 is at (-x, -y);
corners 2, 3, 4 follow counter-clockwise, each one corner 1 turned by 90 deg.

What changed from v1:
 * The posts are 2020 extrusions standing in the user's printed feet (one foot on the
   base, one foot upside-down under the top plate). Foot hole pattern from the user:
   centre M5 into the post end, four screws at (+-24, 0) and (0, +-24).
 * The pulley no longer caps the post. A printed SWIVEL HOUSING holds the 608 bearing
   and is screwed to the underside of the top plate with three M4 screws. The yoke,
   wheel, spacer and bolts are the same parts as before.
 * Plate is 600 x 600 (see PLATE below for why 500 no longer fits).
"""
import math, os, sys
import numpy as np
import cadquery as cq
from cadquery import Vector, Location
import ezdxf
import shapely
from shapely.geometry import box as sbox, Point, Polygon, MultiPoint
from shapely.ops import unary_union
from shapely import affinity

here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [here, os.path.dirname(here)]
import cdpr_swivel_pulley as P

# ---------------------------------------------------------------------
# 1. INPUTS
# ---------------------------------------------------------------------
# Why 600 and not 500: a pulley must sit outside the platform's reach in BOTH x and y
# (|x|, |y| > 200), and inside the plate. On a 500 plate that zone is the corner square
# 200..250 -- which is exactly where a 64 mm foot centred at the corner would sit.
PLATE    = 600.0
PLATE_T  = 8.0          # measured MDF
BASE     = 600.0
H        = 300.0          # wheel-centre height above the work surface
WORK     = 400.0          # platform corners must stay inside this square
PLAT     = 50.0           # platform side; cables attach at its corners
ZB_RANGE = (0.0, 100.0)   # cable-attachment heights swept (covers 50 mm of travel anywhere in 0-100)

# The user's foot. ASSUMED sizes (only the hole pattern was given) -- measure yours and edit:
FOOT_W      = 64.0        # flange width (holes at +-24 leave 8 mm to the edge)
FOOT_RAD    = 5.0         # flange corner radius
FOOT_T      = 5.0         # flange thickness; the post end sits on the flange
FOOT_H      = 35.0        # total height, flange + socket
FOOT_SOCK   = 30.0        # socket outer width at the top
FOOT_HOLE_D = 4.5         # ASSUMED M4 screws for the four foot holes
FOOT_HOLE_O = 24.0        # from the user: (+-24, 0), (0, +-24)
FOOT_M5_D   = 5.5         # from the user: centre M5 into the post end

# Swivel housing (printed, screwed under the plate). Same height as the old bracket's
# top plate (10 mm) so the yoke and wheel hang exactly where they did before.
HOUS_T     = P.plate_t    # 10
HOUS_BOSS  = 15.0         # boss radius: 22.1 mm bearing pocket + ~4 mm wall
EARS       = [(0.0, 32.0), (120.0, 22.0), (-120.0, 22.0)]   # (angle from the inward diagonal, radius)
# The inboard ear sits at r = 32 so its screw tip clears the yoke, whose front corners
# sweep out to r = 25.1. The other two ears are 120 deg round, away from the foot.
EAR_PAD    = 6.0
M4_D       = 4.5
M4_NUT_AF, M4_NUT_DEPTH = 7.3, 3.5
GAP        = 2.0          # minimum gap between the housing and the top foot under the plate
SEAT_SINK  = 0.25         # bearing top face sits this far below the housing's plate face

# ---------------------------------------------------------------------
# 2. DERIVED GEOMETRY
# ---------------------------------------------------------------------
post_c   = PLATE / 2 - FOOT_W / 2                  # 268: foot flange flush with the plate edge
plate_z  = H - (P.zc - 1) + HOUS_T                 # 342: plate underside (wheel 32 below housing, housing 10)
post_len = plate_z - 2 * FOOT_T                    # 332: post ends rest on the two foot flanges
r        = P.r_eff

def rot2(pt, deg):
    a = math.radians(deg); x, y = pt
    return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))

def corner_rot(k): return 90.0 * k
def post_xy(k):    return rot2((-post_c, -post_c), corner_rot(k))

def foot_poly(k, half=FOOT_W / 2, rad=FOOT_RAD):
    cx, cy = post_xy(k)
    return sbox(cx - half + rad, cy - half + rad, cx + half - rad, cy + half - rad).buffer(rad, 16)

def foot_half_at(h):
    """half-width of the foot's envelope at height h above its flange face (flange, then a
    pyramid of gussets up to the socket). Used for both feet."""
    if h <= FOOT_T: return FOOT_W / 2
    if h >= FOOT_H: return P.ext / 2
    return FOOT_W / 2 - (FOOT_W / 2 - FOOT_SOCK / 2) * (h - FOOT_T) / (FOOT_H - FOOT_T)

# --- housing outline (housing frame: origin on the swivel axis, +x toward the robot centre)
def lobe(c1, r1, c2, r2):
    return unary_union([Point(c1).buffer(r1, 48), Point(c2).buffer(r2, 48)]).convex_hull

def pin_pts():
    return [(P.lug_R * math.cos(math.radians(s * P.lug_alpha)),
             P.lug_R * math.sin(math.radians(s * P.lug_alpha))) for s in (1, -1)]

def ear_pts():
    return [(rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a))) for a, rr in EARS]

def housing_outline_local():
    parts = [Point(0, 0).buffer(HOUS_BOSS, 64)]
    parts += [lobe((0, 0), HOUS_BOSS, e, EAR_PAD) for e in ear_pts()]
    parts += [lobe((0, 0), HOUS_BOSS, p, P.lug_r + 2) for p in pin_pts()]
    return unary_union(parts)

def to_world(k, ax, pts_or_geom):
    """housing frame -> world for corner k with the axis at (+-ax, +-ax)"""
    g = affinity.rotate(pts_or_geom, 45 + corner_rot(k), origin=(0, 0))
    axy = rot2((-ax, -ax), corner_rot(k))
    return affinity.translate(g, axy[0], axy[1])

# Push the pulley as far out as the top foot allows (further out = more tension margin).
def find_axis():
    loc = housing_outline_local()
    a = 200.0
    while to_world(0, a + 0.5, loc).distance(foot_poly(0)) >= GAP:
        a += 0.5
    return a
ax = find_axis()

def axis_xy(k): return rot2((-ax, -ax), corner_rot(k))

# ---------------------------------------------------------------------
# 3. CABLES (same tangent model as the controller)
# ---------------------------------------------------------------------
def exit_point(k, B):
    Ax, Ay = axis_xy(k)
    dx, dy = B[0] - Ax, B[1] - Ay
    rho = math.hypot(dx, dy); u = (dx / rho, dy / rho)
    d = math.hypot(rho - r, B[2] - H)
    alpha = math.atan2(B[2] - H, rho - r) + math.acos(r / d)
    s, z = r + r * math.cos(alpha), H + r * math.sin(alpha)
    return np.array([Ax + s * u[0], Ay + s * u[1], z]), math.degrees(math.atan2(dy, dx))

def platform_corner(k, c, zb):
    off = rot2((-PLAT / 2, -PLAT / 2), corner_rot(k))
    return (c[0] + off[0], c[1] + off[1], zb)

def cable_samples(n_grid=15, n_z=5, n_t=60, edge_dense=True):
    """points along every cable over the workspace, as an (N, 4) array: x, y, z, cable index"""
    lim = WORK / 2 - PLAT / 2
    g = list(np.linspace(-lim, lim, n_grid))
    cs = [(x, y) for x in g for y in g]
    if edge_dense:
        e = np.linspace(-lim, lim, 71)
        cs += [(x, y) for x in e for y in (-lim, lim)] + [(x, y) for y in e for x in (-lim, lim)]
    out = []
    for zb in np.linspace(*ZB_RANGE, n_z):
        for c in cs:
            for k in range(4):
                B = np.array(platform_corner(k, c, zb)); E, _ = exit_point(k, B)
                t = np.linspace(0, 1, n_t)[:, None]
                p = E + t * (B - E)
                out.append(np.c_[p, np.full(n_t, k)])
    return np.vstack(out)

# ---------------------------------------------------------------------
# 4. MOTOR PLACEMENT (drum's cable exit directly under the swivel axis)
# ---------------------------------------------------------------------
hub_gap = 1.0
y_hub   = P.mm_t + hub_gap                       # 6
y_t     = y_hub + P.z_g0 + P.groove_L / 2        # 23.5 middle of the groove along the shaft
drum_top = P.axis_h + P.fl_R
# mount-frame footprints with their height ranges (z0, z1)
MOUNT_PARTS = {
    "base plate":   (sbox(-33, -45, 33, 5), 0.0, P.mm_t),
    "upright":      (sbox(-(P.nema_face + 8) / 2, 0, (P.nema_face + 8) / 2, P.mm_t), 0.0, P.axis_h + P.nema_face / 2 + 2),
    "gussets":      (unary_union([sbox(-26, -25, -22, 0), sbox(22, -25, 26, 0)]), 0.0, P.axis_h + 10),
    "motor":        (sbox(-21.15, -53, 21.15, 0), P.axis_h - P.nema_face / 2, P.axis_h + P.nema_face / 2),
    "drum":         (sbox(-P.fl_R, y_hub, P.fl_R, y_hub + P.hub_L + 2 * P.fl_t + P.groove_L + 2),
                     P.axis_h - P.fl_R, drum_top),
}

def mount_geom(k, name, side, psi):
    g, z0, z1 = MOUNT_PARTS[name]
    tl = (side * P.drum_R_eff, y_t)
    g = affinity.rotate(affinity.translate(g, -tl[0], -tl[1]), psi + corner_rot(k), origin=(0, 0))
    a = axis_xy(k)
    return affinity.translate(g, a[0], a[1]), z0, z1

def place_motors(samples, margin=3.0, step=1.0):
    low = samples[samples[:, 2] <= 60]
    best = None
    for side in (1, -1):
        for psi in np.arange(0, 360, step):
            worst = 1e9; ok = True
            for name in MOUNT_PARTS:
                g, z0, z1 = mount_geom(0, name, side, psi)
                xs = np.array(g.exterior.coords) if g.geom_type == "Polygon" else \
                     np.vstack([np.array(q.exterior.coords) for q in g.geoms])
                if np.abs(xs).max() > BASE / 2 - 3: ok = False; break
                half = foot_half_at(z0)
                fp = foot_poly(0, half, min(FOOT_RAD, half - 0.1))
                if g.distance(fp) < margin: ok = False; break
                pts = low[low[:, 2] <= z1 + margin]
                d = shapely.distance(g, shapely.points(pts[:, 0], pts[:, 1])).min() if len(pts) else 1e9
                if d < margin: ok = False; break
                worst = min(worst, d)
            if ok and (best is None or worst > best[0]):
                best = (worst, side, psi)
    return best

# ---------------------------------------------------------------------
# 5. CLEARANCE CHECK (full 3D, all corners)
# ---------------------------------------------------------------------
def clearance_report(samples, side, psi):
    xy = shapely.points(samples[:, 0], samples[:, 1]); z = samples[:, 2]; kk = samples[:, 3]
    rep = {}
    rep["plate underside"] = (plate_z - z).min()
    hz0 = plate_z - HOUS_T - 10            # lowest point of the housing stop pins: 322
    near = []
    for k in range(4):
        hw = to_world(k, ax, housing_outline_local()).buffer(12)    # pins + yoke sweep region
        m = z >= hz0 - 20
        if m.any(): near.append((hz0 - z[m]).min())
    rep["housing / stop pins (vertical gap)"] = min(near) if near else 99
    d_post, d_topfoot, d_basefoot, d_motor, d_rise = 1e9, 1e9, 1e9, 1e9, 1e9
    for k in range(4):
        cx, cy = post_xy(k)
        post = sbox(cx - 10, cy - 10, cx + 10, cy + 10)
        d_post = min(d_post, shapely.distance(post, xy).min())
        for zz_lo, zz_hi, which in [(0, FOOT_H, "base"), (plate_z - FOOT_H, plate_z, "top")]:
            m = (z >= zz_lo) & (z <= zz_hi)
            if not m.any(): continue
            hts = z[m] if which == "base" else plate_z - z[m]
            # distance to the foot envelope at each point's own height
            halves = np.array([foot_half_at(h) for h in hts])
            dx = np.maximum(np.abs(samples[m, 0] - cx) - halves, 0)
            dy = np.maximum(np.abs(samples[m, 1] - cy) - halves, 0)
            d = np.hypot(dx, dy).min()
            if which == "base": d_basefoot = min(d_basefoot, d)
            else: d_topfoot = min(d_topfoot, d)
        for name in MOUNT_PARTS:
            g, z0, z1 = mount_geom(k, name, side, psi)
            m = z <= z1
            if m.any(): d_motor = min(d_motor, shapely.distance(g, xy[m]).min())
        m = (kk != k) & (z >= P.axis_h) & (z <= H)
        if m.any(): d_rise = min(d_rise, shapely.distance(Point(axis_xy(k)), xy[m]).min())
    rep.update({"posts": d_post, "top feet": d_topfoot, "base feet": d_basefoot,
                "motors + drums": d_motor, "other corners' rising cables": d_rise})
    return rep

def swivel_range(samples_grid=21):
    lim = WORK / 2 - PLAT / 2; lo, hi = 1e9, -1e9
    for cx in np.linspace(-lim, lim, samples_grid):
        for cy in np.linspace(-lim, lim, samples_grid):
            B = platform_corner(0, (cx, cy), 50); _, deg = exit_point(0, B)
            rel = (deg - 45 + 180) % 360 - 180; lo, hi = min(lo, rel), max(hi, rel)
    return lo, hi

# ---------------------------------------------------------------------
# 6. PARTS
# ---------------------------------------------------------------------
def poly_prism(poly, z0, h):
    pts = list(poly.exterior.coords)[:-1]
    return cq.Workplane("XY").workplane(offset=z0).polyline(pts).close().extrude(h)

def swivel_housing():
    """Housing frame: swivel axis = z, +x toward the robot centre, underside z = 0,
    top z = 10 (screwed against the plate). Print top-face down: pins and nut pockets face up."""
    cyl = P.cyl
    h = poly_prism(housing_outline_local(), 0, HOUS_T)
    for (px, py) in pin_pts():                                                   # swivel stop pins
        h = h.union(cyl(P.lug_r, 10.01, (px, py, -10)))
    # Bearing seat, sunk SEAT_SINK below the top face. Flush would be wrong: this face
    # is what beds against the plate, so a bearing even 0.05 mm proud would hold the
    # housing off the plate and let it rock on its three ears. Sunk, the plate still
    # caps the outer race (ø20 plate hole vs ø22 race) and the bearing cannot escape.
    h = h.cut(cyl((P.b608_od + P.press_fit) / 2, P.b608_w + 1, (0, 0, HOUS_T - P.b608_w - SEAT_SINK)))
    h = h.cut(cyl(8, HOUS_T, (0, 0, -1)))                                        # clears inner race + yoke ring
    hexd = M4_NUT_AF / math.cos(math.radians(30))
    for (ex, ey) in ear_pts():
        h = h.cut(cyl(M4_D / 2, HOUS_T + 2, (ex, ey, -1)))                       # M4 through
        h = h.cut(cq.Workplane("XY").workplane(offset=-0.01).center(ex, ey)
                  .polygon(6, hexd).extrude(M4_NUT_DEPTH))                       # nut pocket from below
    return h

def foot_placeholder():
    """Envelope stand-in for the user's foot (flange + gusset pyramid + socket). Replace with the real part."""
    f = (cq.Workplane("XY").rect(FOOT_W, FOOT_W).extrude(FOOT_T).edges("|Z").fillet(FOOT_RAD)
         .faces(">Z").workplane().rect(FOOT_W - 2, FOOT_W - 2).workplane(offset=FOOT_H - FOOT_T)
         .rect(FOOT_SOCK, FOOT_SOCK).loft())
    return f.cut(cq.Workplane("XY").workplane(offset=FOOT_T).rect(20.4, 20.4).extrude(FOOT_H))

def plate_holes():
    holes = []
    for k in range(4):
        holes.append((axis_xy(k), 20.0, "swivel bolt head"))
        for e in ear_pts():
            holes.append((to_world(k, ax, Point(e)).coords[0], M4_D, "housing M4"))
        cx, cy = post_xy(k)
        holes.append(((cx, cy), FOOT_M5_D, "foot centre M5"))
        for dx, dy in [(FOOT_HOLE_O, 0), (-FOOT_HOLE_O, 0), (0, FOOT_HOLE_O), (0, -FOOT_HOLE_O)]:
            holes.append(((cx + dx, cy + dy), FOOT_HOLE_D, "foot screw"))
    return holes

def plate_solid():
    pl = cq.Workplane("XY").rect(PLATE, PLATE).extrude(PLATE_T).edges("|Z").fillet(3)
    for (x, y), d, _ in plate_holes():
        pl = pl.cut(cq.Workplane("XY").center(x, y).circle(d / 2).extrude(PLATE_T))
    return pl.translate((0, 0, plate_z))

# ---------------------------------------------------------------------
# 7. DXF
# ---------------------------------------------------------------------
def new_doc():
    doc = ezdxf.new("R2010", setup=True); doc.units = ezdxf.units.MM
    for n, c in (("CUT", 1), ("MARK", 5), ("INFO", 3)): doc.layers.add(n, color=c)
    return doc

def rounded_square(msp, side, rad, layer):
    h = side / 2; b = math.tan(math.radians(90) / 4)
    pts = [(-h + rad, -h, 0), (h - rad, -h, b), (h, -h + rad, 0), (h, h - rad, b),
           (h - rad, h, 0), (-h + rad, h, b), (-h, h - rad, 0), (-h, -h + rad, b)]
    msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": layer})

def outline(msp, geom, layer):
    for g in getattr(geom, "geoms", [geom]):
        msp.add_lwpolyline(list(g.exterior.coords), close=True, dxfattribs={"layer": layer})

def label(msp, text, xy, h=8, layer="MARK"):
    msp.add_text(text, height=h, dxfattribs={"layer": layer}).set_placement(
        xy, align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

def write_plate_dxf(path):
    doc = new_doc(); msp = doc.modelspace()
    rounded_square(msp, PLATE, 3, "CUT")
    for (x, y), d, _ in plate_holes():
        msp.add_circle((x, y), d / 2, dxfattribs={"layer": "CUT"})
    for k in range(4):     # engraved on the TOP face, so these are the outlines seen from above
        outline(msp, to_world(k, ax, housing_outline_local()), "MARK")
        outline(msp, foot_poly(k), "MARK")
        label(msp, str(k + 1), rot2((-150, -150), corner_rot(k)), 20)
    outline(msp, sbox(-WORK / 2, -WORK / 2, WORK / 2, WORK / 2), "INFO")
    label(msp, f"TOP PLATE {PLATE:.0f}x{PLATE:.0f}x{PLATE_T:.0f} MDF  CUT=red  MARK=blue engrave  INFO=green ignore",
          (0, 0), 7, "INFO")
    doc.saveas(path)

def write_base_dxf(path, side, psi):
    doc = new_doc(); msp = doc.modelspace()
    rounded_square(msp, BASE, 5, "CUT")
    for k in range(4):
        cx, cy = post_xy(k)
        msp.add_circle((cx, cy), FOOT_M5_D / 2, dxfattribs={"layer": "CUT"})
        for dx, dy in [(FOOT_HOLE_O, 0), (-FOOT_HOLE_O, 0), (0, FOOT_HOLE_O), (0, -FOOT_HOLE_O)]:
            msp.add_circle((cx + dx, cy + dy), FOOT_HOLE_D / 2, dxfattribs={"layer": "CUT"})
        outline(msp, foot_poly(k), "MARK")
        for sx in (-29, 29):           # motor-mount M5 slots
            tl = (side * P.drum_R_eff, y_t)
            a = axis_xy(k)
            ends = [affinity.translate(affinity.rotate(Point(sx - tl[0], yy - tl[1]), psi + corner_rot(k),
                                                       origin=(0, 0)), a[0], a[1]) for yy in (-38, -28)]
            outline(msp, unary_union([e.buffer(2.75, 24) for e in ends]).convex_hull, "CUT")
        for name in ("base plate", "drum"):
            outline(msp, mount_geom(k, name, side, psi)[0], "MARK")
        a = axis_xy(k)
        msp.add_line((a[0] - 5, a[1]), (a[0] + 5, a[1]), dxfattribs={"layer": "MARK"})
        msp.add_line((a[0], a[1] - 5), (a[0], a[1] + 5), dxfattribs={"layer": "MARK"})
        label(msp, str(k + 1), rot2((-150, -150), corner_rot(k)), 20)
    outline(msp, sbox(-WORK / 2, -WORK / 2, WORK / 2, WORK / 2), "MARK")
    label(msp, f"BASE {BASE:.0f}x{BASE:.0f}: feet + motor mounts. Cross = where each cable rises. Square = 400x400 work area",
          (0, 0), 7, "INFO")
    doc.saveas(path)

# ---------------------------------------------------------------------
# 8. ASSEMBLY
# ---------------------------------------------------------------------
def assembly(side, psi):
    parts = dict(wheel=P.wheel(), yoke=P.yoke(), housing=swivel_housing(), drum=P.drum(),
                 mount=P.motor_mount(), foot=foot_placeholder())
    motor = cq.Workplane().box(42.3, 48, 42.3).translate((0, -24, P.axis_h))
    asm = cq.Assembly(name="cdpr_frame_v2")
    asm.add(cq.Workplane().rect(BASE, BASE).extrude(-18), name="base_placeholder", color=cq.Color(0.85, 0.75, 0.6))
    asm.add(plate_solid(), name="top_plate", color=cq.Color(0.75, 0.6, 0.45, 0.6))
    for k in range(4):
        cx, cy = post_xy(k)
        asm.add(cq.Workplane().center(cx, cy).rect(20, 20).extrude(post_len).translate((0, 0, FOOT_T)),
                name=f"post_{k+1}", color=cq.Color("gray"))
        asm.add(parts["foot"], name=f"foot_base_{k+1}", loc=Location(Vector(cx, cy, 0)), color=cq.Color("steelblue"))
        asm.add(parts["foot"], name=f"foot_top_{k+1}",
                loc=Location(Vector(cx, cy, plate_z), Vector(1, 0, 0), 180), color=cq.Color("steelblue"))
        Ax, Ay = axis_xy(k)
        hl = Location(Vector(Ax, Ay, plate_z - HOUS_T), Vector(0, 0, 1), 45 + corner_rot(k))
        asm.add(parts["housing"], name=f"swivel_housing_{k+1}", loc=hl, color=cq.Color("royalblue"))
        yl = hl * Location(Vector(0, 0, -1))
        asm.add(parts["yoke"], name=f"yoke_{k+1}", loc=yl, color=cq.Color("orange"))
        wl = yl * Location(Vector(r, 0, P.zc)) * Location(Vector(), Vector(1, 0, 0), 90)
        asm.add(parts["wheel"], name=f"wheel_{k+1}", loc=wl, color=cq.Color("lightgray"))
        q = rot2((-side * P.drum_R_eff, -y_t), psi + corner_rot(k))
        ml = Location(Vector(Ax + q[0], Ay + q[1], 0), Vector(0, 0, 1), psi + corner_rot(k))
        asm.add(parts["mount"], name=f"motor_mount_{k+1}", loc=ml, color=cq.Color("seagreen"))
        asm.add(motor, name=f"nema17_{k+1}", loc=ml, color=cq.Color(0.2, 0.2, 0.2))
        dl = ml * Location(Vector(0, y_hub, P.axis_h), Vector(1, 0, 0), -90)
        asm.add(parts["drum"], name=f"drum_{k+1}", loc=dl, color=cq.Color("gold"))
    return asm, parts

if __name__ == "__main__":
    out = os.path.join(here, "out_v2"); os.makedirs(out, exist_ok=True)
    print(f"posts at ±{post_c}  post length {post_len:.0f}  swivel axes at ±{ax:.1f}  plate underside z={plate_z:.0f}")
    S = cable_samples()
    best = place_motors(S)
    if best is None: sys.exit("no motor orientation fits")
    clr_m, side, psi = best
    print(f"motor mount: drum cable side {side:+d}, turned {psi:.0f} deg, worst cable clearance {clr_m:.1f} mm")
    rep = clearance_report(S, side, psi)
    print("minimum clearances (mm):", {k: round(float(v), 1) for k, v in rep.items()})
    lo, hi = swivel_range(); print(f"swivel needed {lo:.1f} .. {hi:.1f} deg (stops ±{P.stop_deg})")
    write_plate_dxf(os.path.join(out, f"top_plate_{PLATE:.0f}x{PLATE:.0f}x{PLATE_T:.0f}.dxf"))
    write_base_dxf(os.path.join(out, f"base_{BASE:.0f}x{BASE:.0f}_layout.dxf"), side, psi)
    asm, parts = assembly(side, psi)
    printable = dict(swivel_housing=parts["housing"], yoke=parts["yoke"], wheel=parts["wheel"],
                     spacer=P.spacer(), fit_gauge=P.fit_gauge(), drum=parts["drum"],
                     motor_mount=parts["mount"])
    for nm, wp in printable.items():
        cq.exporters.export(wp, os.path.join(out, f"{nm}.step"))
        cq.exporters.export(wp, os.path.join(out, f"{nm}.stl"), tolerance=0.02, angularTolerance=0.1)
        print(f"  {nm:15s} valid={wp.val().isValid()} volume={wp.val().Volume():8.0f} mm^3")
    cq.exporters.export(plate_solid(), os.path.join(out, "top_plate.step"))
    asm.save(os.path.join(out, "cdpr_frame_v2_assembly.step"))
    hv = parts["housing"].val(); print(f"housing valid={hv.isValid()} volume={hv.Volume():.0f} mm^3")
    for (x, y), d, what in plate_holes()[:9]:
        print(f"  corner 1 {what:17s} Ø{d:4.1f} at ({x:8.2f}, {y:8.2f})")
    np.save(os.path.join(out, "_layout.npy"), np.array([side, psi, ax]))
