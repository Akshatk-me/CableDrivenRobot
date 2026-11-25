# Assembling a pulley head (frame v2)

Four identical heads, one per corner, hanging from the underside of the 600 × 600 top plate.
Source: `hardware/CAD/cdpr_frame_v2/` — `frame_v2.py` (frame, housing, plate, DXFs) which
imports `cdpr_swivel_pulley.py` (yoke, wheel, spacer, drum, motor mount, fit gauge).

The **swivel housing is unchanged from the one already printed** — 12209 mm³ before and after
every edit below. The yoke and wheel are new; the frame layout, plate holes and both DXFs are
bit-identical, so nothing you have cut or drilled is affected.

```
cd hardware/CAD/cdpr_frame_v2
uv run python frame_v2.py          # writes out_v2/
```

direnv loads the dev shell on `cd`, so there is nothing to activate. `frame_v2.py` also needs
`shapely` and `ezdxf`, which are installed in `.venv` but not yet declared in `pyproject.toml` —
`uv add shapely ezdxf` when you get a moment.

## What goes into one head

| | Part | Qty | Note |
|---|---|---|---|
| printed | `swivel_housing` | 1 | **already printed** |
| printed | `yoke` | 1 | new: arms widened for the wheel lip, cheeks + keeper pins, nut slot raised |
| printed | `wheel` | 1 | new: bearing seats against a 0.8 mm lip |
| printed | `spacer` | 0–2 | ø11 × 1 mm shim, only if the yoke rubs the housing |
| bought | 608RS bearing, seals out | 2 | one in the housing, one in the wheel |
| bought | M8 × 20 socket cap screw | 1 | swivel; drops in from above through the plate, **no washer** |
| bought | M8 nut, plain | 1 | slides into the yoke's crossbar slot |
| bought | M8 × 30 bolt + nyloc | 1 | wheel axle |
| bought | M3 × 25 bolt + nyloc | 2 | cable keeper pins |
| bought | M4 × 18 screw + M4 nut | 3 | housing ears up into the 8 mm plate |

No fairlead in v2: `place_motors` already puts the drum's cable exit directly under the swivel
axis, so the cable rises on the axis by construction. The only drift left is the groove walking
12 mm along the drum over its 12 turns, which over a 342 mm rise is about 1° — it moves the
tangent point by 0.2 mm, which is nothing.

## Step 0 — before printing

1. Caliper a bearing: 8 × 22 × 7 (a 608). Ours are **608RS**, same size, rubber seals.
2. Print `fit_gauge` (10 min). Push a bearing into each of the four pockets; the marker holes
   count 1–4 in the order of `gauge_fits = (0.0, 0.1, 0.2, 0.3)`. Take the one that needs thumb
   pressure and then holds, put it in `press_fit`, re-run. This measures your printer, not the
   bearing: ø22 holes typically come out 0.1–0.3 mm undersize.
3. **Take the seals out of all 8 bearings** and degrease them — see "Seals" below. Do it before
   anything is pressed together.

PLA, 0.2 mm, 4 walls, 40 % infill. `yoke`: one cheek flat on the bed, so the layers lie in the
plane the cable bends it in; supports on, for the ring and the nut slot. `wheel`: lip face down,
no supports.

## Seals

608RS has rubber contact seals and a grease pack, and this mechanism runs on almost nothing.
Typical breakaway figures (not measured — worth checking on your bench):

| Bearing state | Breakaway | Tension difference needed to roll the wheel | vs the 0.5 N slack limit (D-11) |
|---|---|---|---|
| 608RS as bought | ~1.5 mN·m | 0.11 N | 23 % |
| 608ZZ | ~0.3 mN·m | 0.02 N | 5 % |
| seals out, degreased, light oil | ~0.05 mN·m | 0.004 N | 1 % |

The swivel is the binding case. At the 0.5 N slack limit the cable can only twist the yoke with
0.6 mN·m when it is 5° off axis and 1.2 mN·m at 10° — both under a sealed bearing's ~1.5 mN·m.
The yoke would sit misaligned at low tension, which is Q-F5 happening and breaks the one
assumption ADR-0009 rests on. Lift each seal out with a pin under its inner edge (they sit in a
groove in the outer race and come out undamaged), wash with IPA, one drop of thin oil. Keep the
seals.

## Step 1 — wheel

Press a 608 in **from the open face** until it bottoms on the lip, which is on the far side so it
cannot be pushed out in service. Press on the outer race only.

## Step 2 — wheel into the yoke

Wheel between the cheeks, M8 × 30 through one cheek → bearing → other cheek, nyloc on the far
side. Tighten hard: the 1.5 mm bosses land on the bearing's **inner** race, so the cheeks clamp
the inner race solid and the wheel still spins. 1.5 + 7 + 1.5 = 10.0 mm, which is exactly the gap
between the cheeks, so an in-spec bearing can never bind. Flick the wheel — it should coast.

**Do not fit the keeper pins yet.**

## Step 3 — swivel, on the bench

Build the whole head before it goes near the plate.

1. Drop a 608 into the housing pocket from the top. It bottoms on the shoulder at z = 3, which
   is what carries it: the cable load pulls the yoke down, so the outer race is pressed onto
   that shoulder, not held by the press fit. Once the head is screwed to the plate, the plate
   caps the race from above (ø20 plate hole against a ø22 race) and it cannot escape either way.
   The seat is 0.25 mm deeper than the bearing so the race can never stand proud of the face
   that beds against the plate. **On the housings already printed the seat is exactly 7.00 mm:**
   drop a bearing in and lay a straightedge across the top face — if it stands proud at all, put
   0.2 mm of tape under the three ears, or reprint from the new file.
2. Slide a plain M8 nut into the slot in the back face of the yoke's crossbar (it cannot go in
   from below — an arm sits under part of the pocket). The slot stops it turning.
3. Hold the yoke under the housing, ring poking up into the ø16 bore, and run an **M8 × 20 socket
   cap screw** down from the top, through the bearing, into the nut. Tighten.

**No washer under that head.** The head bears straight on the bearing's inner race. The length
budget is exact: the head sits at z = 9.75 (the bearing top, 0.25 below the housing face), a 20 mm
shank reaches z = −10.25, and the far face of the nut is at −10.25. A 1.6 mm washer would leave
only 4.9 of 6.5 mm of thread in the nut. If you want a washer, you need an M8 × 22.

Bolt length is not free here. The bolt has to reach the far face of the nut and must not hit the
slot floor: at 20 mm it reaches exactly, with all 6.5 mm of nut engaged. An M8 × 25 bottoms out
2 mm into the floor and will split it. If you have only 25s, cut them to 20 and chase the thread.

Nothing under that head may reach ø18, or it bridges onto the bearing's outer race and locks the
swivel — which is the other reason to leave the washer out. The yoke should hang 1.25 mm below the housing and swing freely to the stops at ±50°;
the work area needs ±41.2°, so there is 9° in hand. If it rubs, add a `spacer` shim.

## Step 4 — head onto the plate

Press three M4 nuts into the pockets in the housing's underside (a dab of tape holds them while
you work). Offer the head up to the plate underside, swivel axis over the ø20 hole, and run three
**M4 × 18** screws down from the top of the plate. 8 mm of MDF + 10 mm of housing = 18 mm, so
they reach the far face of the nuts exactly. (A 20 would poke 2 mm below the housing; harmless,
the yoke never sweeps past those ears, but 18 is the clean length.)

The swivel bolt head sits inside the plate's ø20 hole. Use a **socket cap** head and a 6 mm hex
key reaches it down the hole; a 13 mm socket is ~19 mm across and will not fit. The ø20 is pure
clearance — anything from 18 to 22 mm works. The three ø4.5 ear holes are the ones that must be
accurate, because they set where the swivel axis lands; drill the ø20 first, then use the housing
itself as the template for them.

## Step 5 — cable, then keeper pins

Thread the line up from the drum, into the groove, over the top of the wheel and out toward the
platform. **Then** fit the two M3 × 25 keeper pins, finger tight plus a nyloc. They close the
mouth of the groove so a slack cable cannot climb the flange and jam against a cheek. The gap
left between pin and flange is 0.5 mm, the diameter of the cable — that is deliberate, and it is
the floor for this geometry. If a pin hole prints tight, do not open it up; ream it to 3.0.

## Numbers to carry into the model

- cable centreline radius **r_eff = 13.25 mm**
- wheel centre at **z = 300 mm** above the work surface (`H`), on the swivel axis
- swivel axes at **(±225, ±225)**, plate underside z = 342

The first does **not** match `pulley.radius = 0.010` (D-13) in `sim/params.yaml`, and 22 mm of
bearing plus a 2 mm wall means it cannot. The other two give `frame.pulley_axis_points` directly:
(±0.225, ±0.225, 0.300). Both are their own change, with notebooks 01–03 re-run.


## Section drawing

![Swivel head section](images/swivel-stack-section.png)

Regenerate it from the CAD with `python3 docs/images/swivel_section.py` — it reads the real
dimensions out of `cdpr_swivel_pulley.py` and `frame_v2.py`, so it cannot drift from the parts.
